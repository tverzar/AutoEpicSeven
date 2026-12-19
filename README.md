# AutoEpicSeven — English fork

Automation for **Epic Seven, global client in English**, with the new Alasio desktop interface.

This is a fork of [Rea1-ms/AutoEpicSeven](https://github.com/Rea1-ms/AutoEpicSeven). The fork is
developed and tested for the English global client only.

## Download and run

No Python, Git or Node.js needed. Windows x64.

1. Download [AES-en-v0.0.8-x64.zip](https://github.com/tverzar/AutoEpicSeven/releases/download/AES-en-v0.0.8/AES-en-v0.0.8-x64.zip)
   (about 900 MB), or see [all releases](https://github.com/tverzar/AutoEpicSeven/releases).
2. Unzip it to a new folder.
3. Run `toolkit\WebApp\AES.exe`.
4. If it asks for a password: `epicseven7` (change it in `config\deploy.yaml`).
5. Set your emulator address on the **Device** page. The game must be in English, 1280x720.

Alasio's own updater is disabled on purpose (the upstream update would replace the English support). The fork has its own check, see below.

## What works on the English client

- Game launch, login and recovery from connection-lost popups
- Daily: mission rewards, Sanctuary, mail, shop, free summon, pets, check-ins
- Monthly Sanctuary (Heart of Orbis)
- Arena: NPC and player battles
- Guild activities and weekly rewards
- Secret Shop refreshes
- Events: Golden Destiny, Artena's Idle Forge, Shadow Company
- Story progression: battles, cutscenes, moving to the next chapter
- Dimensional Exploration
- Stamina farming (Hunt and Spirit Altar) and Automaton Tower
- Coupon codes: enter them in Daily → Redeem Gift Codes
- Version and updates: Device page, bottom card. The app checks GitHub releases and shows a link or installs the small code update

## Known limitations

- Stamina farming does not cover Episode, Side Story and Urgent Tasks. Automaton Tower takes the level you chose in game and the first offered Device, and does not refill stamina with Leif.
- Not yet verified in live runs: buying bookmarks in Secret Shop, the final pet release click,
  the Arena rank-up screen, the "Date Changed" dialog.
- Story progression will not start if a locked stage is selected. Select an available stage first.

More details for the English client: [ENGLISH_CLIENT.md](ENGLISH_CLIENT.md).

## Development

The default branch is `alasio-en`. Build notes: [deploy/Windows/BUILDING.md](deploy/Windows/BUILDING.md).

## Credits

[Rea1-ms/AutoEpicSeven](https://github.com/Rea1-ms/AutoEpicSeven), built on
[StarRailCopilot](https://github.com/LmeSzinc/StarRailCopilot) and the Alas framework.
