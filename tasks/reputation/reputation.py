"""Claim the achievement rewards of the Reputation page (menu).

Every tab has its own "Receive All", which claims at most 30 rewards per press
and shows an "Achievement Reward Received" popup. The task presses it tab by tab
until a press no longer brings that popup. Templates are icon based and work in
every client language.
"""
from module.base.button import ClickButton
from module.base.timer import Timer
from module.logger import logger
from tasks.base.page import page_main, page_reputation
from tasks.base.ui import UI
from tasks.reputation.assets.assets_reputation import RECEIVE_ALL

# Tab icons of the left column. The fifth tab is locked until later.
REPUTATION_TABS = tuple(
    ClickButton((40, y - 25, 80, y + 25), name=f'REPUTATION_TAB_{i + 1}')
    for i, y in enumerate((110, 190, 270, 350))
)
RECEIVE_ALL_CLICK = ClickButton((1040, 640, 1230, 684), name='REPUTATION_RECEIVE_ALL')


class Reputation(UI):
    TASK_NAME = "Reputation"
    TAB_SETTLE_SECONDS = 1.2
    POPUP_WAIT_SECONDS = 3
    MAX_PRESSES_PER_TAB = 20

    def _wait_popup(self) -> bool:
        """After a press: True once the reward popup was seen and closed."""
        timeout = Timer(self.POPUP_WAIT_SECONDS, count=6).start()
        seen = False
        quiet = Timer(1, count=2).start()
        while 1:
            self.device.screenshot()
            if self.handle_touch_to_close(interval=1.2):
                seen = True
                timeout.reset()
                quiet.reset()
                continue
            if self.handle_network_error():
                timeout.reset()
                continue
            if seen and quiet.reached():
                self.device.click_record_clear()
                return True
            if not seen and timeout.reached():
                return False

    def _receive_all_enabled(self) -> bool:
        """The button is bright green when something can be claimed, dim otherwise."""
        return self.appear(RECEIVE_ALL) and self.match_color(RECEIVE_ALL, threshold=25)

    def _claim_tab(self, tab: ClickButton) -> int:
        self.device.click(tab)
        self.device.sleep(self.TAB_SETTLE_SECONDS)
        presses = misses = 0
        for _ in range(self.MAX_PRESSES_PER_TAB):
            self.device.screenshot()
            if not self._receive_all_enabled():
                break
            self.device.click(RECEIVE_ALL_CLICK)
            if self._wait_popup():
                presses += 1
                misses = 0
            else:
                # Bright button but no reward popup: allow one retry, then give up.
                misses += 1
                if misses >= 2:
                    logger.warning(f'{tab.name}: Receive All is active but nothing was claimed')
                    break
        logger.info(f'{tab.name}: claimed in {presses} press(es)')
        return presses

    def run(self):
        logger.hr('Reputation', level=1)
        if not self.device.app_is_running():
            from tasks.login.login import Login
            Login(self.config, device=self.device).app_start()

        self.ui_goto(page_reputation, skip_first_screenshot=True)
        total = sum(self._claim_tab(tab) for tab in REPUTATION_TABS)
        logger.info(f'Reputation: {total} claim press(es)')
        self.ui_goto(page_main, skip_first_screenshot=True)
        self.task_config.task_delay(server_update=True)
        return True
