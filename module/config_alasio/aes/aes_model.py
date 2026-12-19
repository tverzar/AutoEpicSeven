import typing as t

import alasio.config.alasio.group_export as a
import msgspec as m
import typing_extensions as e


# This file was auto-generated, do not modify it manually. To generate:
# ``` python -m module.config.gen ```

LITERAL_Game_PackageName = t.Literal['auto', 'CN-Official', 'OVERSEA-Play']
LITERAL_Game_GameLanguage = t.Literal['auto', 'cn', 'en']
LITERAL_Game_GameClient = t.Literal['android', 'cloud_android']


class Game(a.GroupBase):
    PackageName: LITERAL_Game_PackageName = 'auto'
    GameLanguage: LITERAL_Game_GameLanguage = 'cn'
    GameClient: LITERAL_Game_GameClient = 'android'


class Notifications(a.GroupBase):
    SystemNotification: bool = False


LITERAL_AppUpdate_Version = t.Literal['0.0.7']
LITERAL_AppUpdate_Mode = t.Literal['notify', 'install', 'never']


class AppUpdate(a.GroupBase):
    Version: LITERAL_AppUpdate_Version = '0.0.7'
    Mode: LITERAL_AppUpdate_Mode = 'notify'


class AesScheduler(a.SchedulerUedit):
    ServerUpdate: str = '02:00'


class ManualRequest(AesScheduler):
    Enable: bool = False
    NextRun: a.T_DATETIME = a.DEFAULT_TIME
    ServerUpdate: str = '02:00'
