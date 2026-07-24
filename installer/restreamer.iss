; Inno Setup installer for Restreamer.
; Builds RestreamerSetup.exe which: asks for admin (UAC), installs restreamer.exe,
; ensures the WebView2 runtime, creates a Desktop icon, adds a firewall allow-rule,
; and registers the ONSTART Scheduled Task so streaming auto-starts in the background
; after every power-on. Compile with:  iscc installer\restreamer.iss

#define AppName "Restreamer"
#define AppVersion "1.0.0"
#define AppExe "restreamer.exe"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Restreamer
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=RestreamerSetup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
; SetupIconFile=restreamer.ico   ; optional: drop a restreamer.ico here to brand the installer
UninstallDisplayIcon={app}\{#AppExe}

[Files]
; The PyInstaller output (ffmpeg is bundled inside the exe).
Source: "..\agent\dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
; WebView2 Evergreen bootstrapper (downloaded into installer\ before compiling).
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsWebView2

[Icons]
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"

[Run]
; 1) Ensure WebView2 runtime (needed by the app's native window).
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; \
  StatusMsg: "Installing WebView2 runtime..."; Flags: waituntilterminated; Check: NeedsWebView2

; 2) Firewall allow-rule for the app (outbound to the cloud).
Filename: "{sys}\netsh.exe"; \
  Parameters: "advfirewall firewall add rule name=Restreamer dir=out action=allow program=""{app}\{#AppExe}"" enable=yes profile=any"; \
  Flags: runhidden

; 3) Auto-start on power-on: ONSTART Scheduled Task running the headless worker as SYSTEM.
Filename: "{sys}\schtasks.exe"; \
  Parameters: "/create /tn Restreamer /tr ""\""{app}\{#AppExe}\"" --background"" /sc onstart /ru SYSTEM /rl HIGHEST /f"; \
  Flags: runhidden

; 4) Launch the setup GUI now.
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName} setup"; \
  Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\schtasks.exe"; Parameters: "/delete /tn Restreamer /f"; Flags: runhidden; RunOnceId: "DelTask"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=Restreamer"; Flags: runhidden; RunOnceId: "DelFw"
Filename: "{sys}\taskkill.exe"; Parameters: "/im {#AppExe} /f"; Flags: runhidden; RunOnceId: "KillApp"

[Code]
// Detect whether the WebView2 Evergreen runtime is already installed.
function NeedsWebView2(): Boolean;
var
  v: String;
begin
  Result := not (
    RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) or
    RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v) or
    RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v)
  );
end;
