; UGCW Battle AI - Windows installer (Inno Setup 6).
;
; Build (after installer\build_package.py has made dist\ugcw-battle-ai-v<version>\):
;   ISCC.exe /DAppVersion=0.1.5-beta installer\ugcw-battle-ai.iss
; Output: dist\UGCW-Battle-AI-v<version>-Setup.exe
;
; The exe unpacks the release package into the user's local app data (no administrator rights) and then runs
; INSTALL.bat, the same console setup as in the zip: Python 3.10, game DLL backup and install, planner server,
; model and options, shortcuts. It installs no uninstaller of its own: the mod is turned off with
; "Restore original game DLL (mod off).bat" in the install folder.

#ifndef AppVersion
  #error Pass the version: ISCC /DAppVersion=x.y.z installer\ugcw-battle-ai.iss
#endif
#define PackageDir "..\dist\ugcw-battle-ai-v" + AppVersion

[Setup]
AppId={{75FC0F54-CA73-46C6-85AD-8391AAE40939}
AppName=UGCW Battle AI
AppVersion={#AppVersion}
AppVerName=UGCW Battle AI {#AppVersion}
AppPublisher=UGCW Battle AI contributors
AppPublisherURL=https://github.com/mmtt-bit/ugcw-battle-ai
AppSupportURL=https://discord.gg/NmHUGvq
DefaultDirName={localappdata}\UGCW Battle AI\setup-{#AppVersion}
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
Uninstallable=no
CreateUninstallRegKey=no
LicenseFile={#PackageDir}\LICENSE
InfoBeforeFile={#PackageDir}\HOW_TO_INSTALL.txt
OutputDir=..\dist
OutputBaseFilename=UGCW-Battle-AI-v{#AppVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "{#PackageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Run]
Filename: "{app}\INSTALL.bat"; WorkingDir: "{app}"; Flags: postinstall shellexec; \
  Description: "Run the UGCW Battle AI setup now (Python, game DLL, model, options)"
