#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif
[Setup]
AppId={{C97D04C0-F348-43D1-9DC0-BFA22E81D735}
AppName=Ajde.
AppVersion={#AppVersion}
AppPublisher=CodeByNedo
AppPublisherURL=https://github.com/CodeByNedo/learning-app
AppUpdatesURL=https://github.com/CodeByNedo/learning-app/releases
DefaultDirName={localappdata}\Programs\Ajde
DefaultGroupName=Ajde.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=Ajde-Setup-{#AppVersion}
SetupIconFile=..\assets\ajde.ico
UninstallDisplayIcon={app}\Ajde.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
AppMutex=Ajde.LearningApp.Installed
InfoBeforeFile=install-info.txt

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: checkedonce

[Files]
Source: "..\dist\Ajde\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Files]
Source: "..\build\prerequisites\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: not WebViewInstalled

[Icons]
Name: "{group}\Ajde."; Filename: "{app}\Ajde.exe"; AppUserModelID: "Ajde.LearningApp.Desktop"
Name: "{autodesktop}\Ajde."; Filename: "{app}\Ajde.exe"; Tasks: desktopicon; AppUserModelID: "Ajde.LearningApp.Desktop"

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "Installing Microsoft Edge WebView2 Runtime (internet required)..."; Flags: waituntilterminated; Check: not WebViewInstalled
Filename: "{app}\Ajde.exe"; Description: "Open Ajde."; Flags: nowait postinstall skipifsilent; Check: WebViewInstalled

[Code]
function WebViewInstalled: Boolean;
var
  Version: String;
begin
  Result := (RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0')) or
    (RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
end;
