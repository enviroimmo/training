// OneDrive-Abgleich: dieselbe App-Registrierung in Microsoft Entra wie die Begehungs-App.
// In Entra muss zusätzlich die Umleitungs-URI https://enviroimmo.github.io/training/ (Single-Page-Anwendung) eingetragen sein.
window.BAHNFREI_CONFIG = {
  clientId: '5e2d3fd7-dd79-47a7-aa8a-e7821adc89e7',  // Anwendungs-ID (Client)
  tenantId: '7b51666d-d076-4048-896b-cb4b348ea1cf',  // Verzeichnis-ID (Mandant)
  oneDriveFolder: 'Trainings-App',                     // Ordner in deinem OneDrive
};
