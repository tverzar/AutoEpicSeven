"""Import the upstream daily task translations that are also shown in Alasio."""

from pathlib import Path

from alasio.config_dev.gen_index import IndexGenerator
from alasio.config_dev.parse.base import i18n_json_postprocess, read_json_mapping
from alasio.ext.deep import deep_set


class AesIndexGenerator(IndexGenerator):
    @i18n_json_postprocess('daily')
    def daily_i18n(cls, data):
        source = Path(cls.entry.root) / 'module' / 'config' / 'i18n'
        legacy_daily_args = {
            'Arena': ('OpponentType', 'RealOpponentMaxLevelPercent'),
            'RedeemCode': ('UseAnnouncedCodes', 'Codes'),
            'Pets': (
                'AutoReleaseLowGrade', 'ReleaseGradeS', 'ReleaseGradeA',
                'ReleaseGradeB', 'ReleaseGradeC', 'ReleaseGradeD',
                'IncludeSpecialPets',
            ),
            'JourneyCheckIn': ('_info', 'ClaimDailyReward'),
            'EpicRoadDaily': ('_info', 'ClaimDailyRewards'),
            'GoldenDestiny': ('_info', 'ClaimFreeSummon'),
            'ShadowCompany': ('_info', 'ClaimRequestRewards'),
            'ArteraIdleForge': ('_info', 'StrikeCount'),
        }

        def legacy_row(text):
            row = {'name': text.get('name', ''), 'help': text.get('help', '')}
            options = {
                key: value for key, value in text.items()
                if key not in ('name', 'help') and isinstance(value, str)
            }
            if options:
                row['option_i18n'] = options
            return row

        for language in cls.entry.gui_language:
            legacy = read_json_mapping(source / f'{language}.json')
            for group, arg, text in (
                ('RedeemCode', '_info', legacy['Task']['RedeemCode']),
                ('RedeemCodeRuntime', '_info', legacy['RedeemCodeRuntime']['_info']),
                ('LimitedActivity', 'GetRoyalMaidReward', legacy['LimitedActivity']['GetRoyalMaidReward']),
            ):
                deep_set(data, [group, arg, language], {'name': text['name'], 'help': text['help']})
            for group, args in legacy_daily_args.items():
                for arg in args:
                    text = legacy.get(group, {}).get(arg)
                    if isinstance(text, dict):
                        deep_set(data, [group, arg, language], legacy_row(text))
            reputation = legacy.get('Task', {}).get('Reputation')
            if isinstance(reputation, dict):
                deep_set(
                    data,
                    ['Reputation', '_info', language],
                    {'name': reputation.get('name', ''), 'help': reputation.get('help', '')},
                )
        return data
