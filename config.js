// OneDrive-Abgleich: eigene App-Registrierung „Trainings-App“ in Microsoft Entra
// (Single-Page-Anwendung, Umleitungs-URI https://enviroimmo.github.io/training/, Microsoft Graph: Files.ReadWrite, offline_access, User.Read).
window.BAHNFREI_CONFIG = {
  clientId: '51019c29-c5d5-475e-8a8b-073ebb499e43',  // Anwendungs-ID (Client) der Registrierung „Trainings-App“
  tenantId: '7b51666d-d076-4048-896b-cb4b348ea1cf',  // Verzeichnis-ID (Mandant) enviro.immo
  oneDriveFolder: 'Trainings-App',                     // Ordner in deinem OneDrive
};
