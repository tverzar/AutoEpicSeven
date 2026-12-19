"""Coupon redemption on the English client.

The coupon form is a STOVE web page opened from the in-game notices. Its field,
button and reply are exposed to uiautomator, so only the native notices window
is recognized by template.
"""
import re

from module.base.button import ClickButton
from module.base.timer import Timer
from module.game_info.catalog import aware_time
from module.logger import logger
from tasks.base.page import page_main, page_menu
from tasks.redeem_code.assets.assets_redeem_code import (
    COUPON_BANNER,
    COUPON_MENU_NOTICES,
    COUPON_NOTICES_HEADER,
    COUPON_WEB_CLOSE,
)

# The "Tap to close" label under the notices window.
NOTICES_CLOSE = ClickButton((585, 684, 695, 705), name="COUPON_NOTICES_CLOSE")


def parse_coupon_codes(text: object) -> tuple[str, ...]:
    codes = {}
    for code in re.split(r"[\s,;]+", str(text or "")):
        if not code:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]+", code):
            logger.warning(f"RedeemCode: ignore malformed coupon code {code!r}")
            continue
        codes.setdefault(code, None)
    return tuple(codes)


def classify_coupon_reply(text: str) -> str | None:
    """Map the web alert to a receipt status. None means an unknown reply."""
    text = " ".join(str(text).split()).lower()
    if "has been redeemed" in text:
        return "success"
    if "cannot register any more" in text or "already" in text:
        return "already_redeemed"
    if "invalid coupon" in text or "expired" in text:
        return "not_found"
    return None


class CouponRedeemMixin:
    def _coupon_node(self, **selector):
        return self.device.u2(**selector)

    def _coupon_form_shown(self) -> bool:
        return self._coupon_node(resourceId="txtCoupon").exists

    def _open_coupon_form(self) -> bool:
        """
        Pages:
            in: page_menu
            out: coupon web form
        """
        swipe = Timer(3)
        swipes = 0
        webview = Timer(2)
        for _ in self.loop(timeout=90):
            if self.appear(COUPON_NOTICES_HEADER):
                if self.appear_then_click(COUPON_BANNER, interval=12):
                    continue
                if swipes < 12 and swipe.reached():
                    # Give a freshly opened window time to load its banners.
                    if swipes:
                        self.device.swipe((640, 560), (640, 300))
                    swipe.reset()
                    swipes += 1
                    continue
            elif self.appear_then_click(COUPON_MENU_NOTICES, interval=10):
                continue

            if webview.reached():
                webview.reset()
                if self._coupon_form_shown():
                    return True
            if self.handle_network_error():
                return False
        logger.warning("RedeemCode: timed out opening the coupon form")
        return False

    def _dismiss_coupon_reply(self) -> bool:
        alert = self._coupon_node(resourceId="alert_content")
        for _ in range(3):
            if not alert.exists:
                return True
            button = self._coupon_node(text="OK", className="android.widget.TextView")
            if button.exists:
                button.click()
            self.device.sleep(1.5)
        return not alert.exists

    def _submit_coupon(self, code: str) -> str | None:
        """Submit one code and return the text of the reply, None if there was none."""
        if not self._dismiss_coupon_reply():
            return None
        field = self._coupon_node(resourceId="txtCoupon")
        if not field.exists:
            return None
        field.set_text(code)
        self.device.sleep(1)
        if field.get_text() != code:
            logger.warning(f"RedeemCode: could not verify input for {code}")
            return None

        self._coupon_node(resourceId="add").click()
        alert = self._coupon_node(resourceId="alert_content")
        if not alert.wait(timeout=20):
            logger.warning(f"RedeemCode: no reply for {code}")
            return None
        text = alert.get_text()
        self._dismiss_coupon_reply()
        return text

    def _close_coupon_windows(self) -> bool:
        close = Timer(3)
        for _ in self.loop(timeout=30):
            if self.ui_page_appear(page_main) or self.ui_page_appear(page_menu):
                return True
            if self.appear(COUPON_NOTICES_HEADER):
                if close.reached():
                    close.reset()
                    self.device.click(NOTICES_CLOSE)
                continue
            if self.appear_then_click(COUPON_WEB_CLOSE, interval=3):
                continue
            if close.reached():
                close.reset()
                # An alert dims the close button of the web page.
                self._dismiss_coupon_reply()
        logger.warning("RedeemCode: timed out closing the coupon form")
        return False

    def _announced_codes(self) -> tuple[str, ...]:
        """Active global codes found in the official STOVE announcements."""
        if not getattr(self.task_config.RedeemCode, "UseAnnouncedCodes", True):
            return ()
        try:
            from module.game_info.coupon_feed import refresh
            from module.game_info.redeem_codes import load_redeem_codes

            refresh(log=logger.info)
            return tuple(row.code for row in load_redeem_codes() if row.server == "OVERSEA")
        except Exception as exc:
            logger.warning(f"RedeemCode: could not read the announced codes: {exc}")
            return ()

    def _run_global_en(self) -> bool:
        config = self.task_config
        codes = parse_coupon_codes(config.RedeemCode.Codes)
        for code in self._announced_codes():
            if code not in codes:
                logger.info(f"RedeemCode: announced code {code}")
                codes += (code,)
        results = config.read_receipt("RedeemCodeRuntime", "Results", default={})
        pending = [
            code for code in codes
            if results.get(code, {}).get("status") in (None, "pending")
        ]
        if not pending:
            logger.info("RedeemCode: no unprocessed coupon code")
            config.task_delay(server_update=True)
            return True

        if not self.device.app_is_running():
            from tasks.login.login import Login

            Login(self.config, device=self.device).app_start()
        self.device.screenshot()
        self.ui_goto(page_menu)

        success = self._open_coupon_form()
        if success:
            for code in pending:
                reply = self._submit_coupon(code)
                if reply is None:
                    success = False
                    break
                status = classify_coupon_reply(reply)
                if status is None:
                    logger.warning(f"RedeemCode: {code}: unknown reply {reply!r}")
                    continue
                logger.info(f"RedeemCode: {code}: {status}")
                config.write_receipt(
                    "RedeemCodeRuntime", "Results", (code,),
                    {"status": status, "checked_at": aware_time().isoformat()},
                    merge=True,
                )
                # The web service rate limits quick successive submissions.
                self.device.sleep(3)

        if self._close_coupon_windows():
            self.ui_goto(page_main)
        else:
            success = False
        if success:
            config.task_delay(server_update=True)
        else:
            config.task_delay(success=False)
        return success
