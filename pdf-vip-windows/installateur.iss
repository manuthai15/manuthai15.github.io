[Setup]
AppId={{7E0B7C52-6A4F-4C0E-9B57-2F0D5A1C8E31}
AppName=PDF VIP
AppVersion=2.2
AppPublisher=Emmanuel
DefaultDirName={autopf}\PDF VIP
DefaultGroupName=PDF VIP
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
OutputDir=sortie
OutputBaseFilename=Installer-PDF-VIP
SetupIconFile=logo.ico
UninstallDisplayIcon={app}\PDF VIP.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
ChangesAssociations=yes
CloseApplications=yes

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "bureau"; Description: "Mettre une icône sur le bureau"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\PDF VIP\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\PDF VIP"; Filename: "{app}\PDF VIP.exe"
Name: "{autodesktop}\PDF VIP"; Filename: "{app}\PDF VIP.exe"; Tasks: bureau

[Registry]
Root: HKA; Subkey: "Software\Classes\PDFVIP.Document"; ValueType: string; ValueData: "Document PDF"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\PDFVIP.Document\DefaultIcon"; ValueType: string; ValueData: "{app}\PDF VIP.exe,0"
Root: HKA; Subkey: "Software\Classes\PDFVIP.Document\shell\open\command"; ValueType: string; ValueData: """{app}\PDF VIP.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "PDFVIP.Document"; ValueData: ""; Flags: uninsdeletevalue
Root: HKA; Subkey: "Software\Classes\Applications\PDF VIP.exe\shell\open\command"; ValueType: string; ValueData: """{app}\PDF VIP.exe"" ""%1"""; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\PDF VIP\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "PDF VIP"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\PDF VIP\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Lire, modifier et signer les PDF"
Root: HKA; Subkey: "Software\PDF VIP\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pdf"; ValueData: "PDFVIP.Document"
Root: HKA; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "PDF VIP"; ValueData: "Software\PDF VIP\Capabilities"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\PDF VIP.exe"; Description: "Lancer PDF VIP"; Flags: nowait postinstall skipifsilent
Filename: "{app}\PDF VIP.exe"; Flags: nowait; Check: Relancer

[Code]
function Relancer: Boolean;
begin
  Result := ExpandConstant('{param:RELANCER|0}') = '1';
end;
