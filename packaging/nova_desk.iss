; Script Inno Setup pour l'installateur Windows de NOVA DESK
; 1) Installer Inno Setup 6 : https://jrsoftware.org/isdl.php
; 2) D'abord generer l'exe :  pyinstaller packaging/nova_desk.spec --noconfirm
; 3) Puis compiler ce script avec Inno Setup (ISCC.exe ou l'interface graphique)

#define MyAppName "NOVA DESK"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "NOVA DESK"
#define MyAppExeName "NOVA-Desk.exe"

[Setup]
AppId={{7E1B4C6A-52F8-4B0D-9D8A-2C9E1F0A3B77}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\NOVA Desk
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist\installer
OutputBaseFilename=NOVA-Desk-Setup-{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Creer un raccourci sur le bureau"; \
    GroupDescription: "Raccourcis :"
Name: "autostart"; Description: "Demarrer NOVA DESK avec Windows"; \
    GroupDescription: "Demarrage :"; Flags: unchecked

[Files]
Source: "..\dist\NOVA-Desk\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer {#MyAppName}"; \
    Flags: nowait postinstall skipifsilent
