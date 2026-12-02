# UGCW Battle AI (français)

Mod non officiel pour **Ultimate General: Civil War** : un modèle de langage (Claude par défaut) commande
l'armée de l'ordinateur pendant que vous jouez l'autre camp. Inspiré de
[rome-battle-ai](https://github.com/Cegli865/rome-battle-ai) de Cegli865. Version bêta.

Installation facile (Windows) : téléchargez `UGCW-Battle-AI-v0.1.5-beta-Setup.exe` dans les
[Releases](https://github.com/mmtt-bit/ugcw-battle-ai/releases) et lancez-le (ou décompressez
`ugcw-battle-ai-v0.1.5-beta.zip` et double-cliquez sur `INSTALL.bat`). Il installe Python 3.10 si besoin, trouve le jeu,
sauvegarde la DLL d'origine, installe la DLL moddée et le serveur, demande le modèle et les options principales, et
crée des raccourcis (lancer le serveur, changer les options, réinstaller la DLL après une mise à jour Steam, remettre
la DLL d'origine). L'assistant d'installation est en anglais.

Installation manuelle :
1. **Plugin** : sauvegardez `Assembly-CSharp.dll` (dossier `..._Data\Managed` du jeu), puis suivez
   [`plugin/INSTALL.txt`](plugin/INSTALL.txt) avec dnSpy (12 classes et une ligne dans `BattleLogic.Run()`).
2. **Serveur** : copiez `server/` (par exemple dans `C:\ugcw-ai`) et lancez `python planner_server.py`
   (Python 3.8+, aucun paquet à installer).
3. **Modèle** : choisissez `"backend"` dans `server/config.json` (`claude_code`, `ollama`, `openai_compatible`).
   `"dry_run": true` n'envoie pas les ordres ; passez-le à `false` pour laisser jouer l'IA.
4. Lancez une bataille. F6 affiche ou masque le raisonnement de l'IA.

Aucun fichier du jeu n'est dans ce dépôt. Guide complet (en anglais) : [`docs/user-guide.txt`](docs/user-guide.txt).
Licence MIT.

## Retours et assistance

Rejoignez le Discord J&P et écrivez dans les salons du mod J&P Rebalance : https://discord.gg/NmHUGvq
