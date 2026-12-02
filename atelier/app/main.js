// Atelier en application de bureau (Electron).
// Lance le serveur Python (../serveur.py) s'il ne tourne pas déjà, puis ouvre l'éditeur dans sa propre fenêtre.
// Si le serveur tournait déjà (lancer.bat, Claude…), on s'en sert et on ne l'arrête pas en fermant.
const { app, BrowserWindow, dialog, shell, Menu } = require("electron");
const { spawn, spawnSync } = require("child_process");
const path = require("path");
const fs = require("fs");
const http = require("http");

const PORT = Number(process.env.ATELIER_PORT) || 8765;
const URL = `http://127.0.0.1:${PORT}`;
const DOSSIER = path.join(__dirname, "..");               // tools/editeur
const JOURNAL = path.join(__dirname, "serveur.log");
let serveur = null;                                       // processus Python lancé par nous (sinon null)
let fenetre = null;
let onQuitte = false;

if (!app.requestSingleInstanceLock()) {
  app.quit();
}
app.on("second-instance", () => {
  if (fenetre) {
    if (fenetre.isMinimized()) fenetre.restore();
    fenetre.focus();
  }
});

function demande(chemin, delai = 1500) {
  return new Promise((ok) => {
    const r = http.get(URL + chemin, { timeout: delai }, (res) => {
      let t = "";
      res.on("data", (d) => (t += d));
      res.on("end", () => ok({ code: res.statusCode, texte: t }));
    });
    r.on("error", () => ok(null));
    r.on("timeout", () => { r.destroy(); ok(null); });
  });
}

function trouvePython() {
  for (const [cmd, args] of [["python", []], ["py", ["-3"]]]) {
    const r = spawnSync(cmd, [...args, "-c", "import srctools"], { windowsHide: true });
    if (r.status === 0) return [cmd, args];
    if (r.error === undefined && r.status !== 0) return [cmd, args, "srctools"];
  }
  return null;
}

async function demarreServeur() {
  if (await demande("/api/taches")) return true;          // déjà lancé ailleurs
  const py = trouvePython();
  if (!py) {
    dialog.showErrorBox("Atelier", "Python est introuvable.\n\nInstalle Python 3.10 ou plus (python.org) en cochant « Add Python to PATH ».");
    return false;
  }
  if (py[2]) {
    dialog.showErrorBox("Atelier", `Il manque le module srctools.\n\nDans PowerShell, tape :\n${py[0]} ${py[1].join(" ")} -m pip install srctools`);
    return false;
  }
  const log = fs.openSync(JOURNAL, "w");
  serveur = spawn(py[0], [...py[1], "-u", "serveur.py", "--port", String(PORT)], {
    cwd: DOSSIER, windowsHide: true, stdio: ["ignore", log, log],
    env: { ...process.env, PYTHONIOENCODING: "utf-8" },
  });
  serveur.on("exit", (code) => {
    serveur = null;
    if (!onQuitte) {
      dialog.showErrorBox("Atelier", `Le serveur de l'Atelier s'est arrêté (code ${code}).\n\nDétails : ${JOURNAL}`);
      app.quit();
    }
  });
  for (let i = 0; i < 60; i++) {                           // jusqu'à 30 s
    if (await demande("/api/taches")) return true;
    if (!serveur) return false;
    await new Promise((r) => setTimeout(r, 500));
  }
  dialog.showErrorBox("Atelier", `Le serveur ne répond pas.\n\nDétails : ${JOURNAL}`);
  return false;
}

async function travailEnCours() {
  const r = await demande("/api/taches");
  if (!r) return [];
  try {
    const t = JSON.parse(r.texte).taches || {};
    return Object.entries(t).filter(([, v]) => String(v).startsWith("en cours")).map(([k]) => k);
  } catch { return []; }
}

function creeFenetre() {
  fenetre = new BrowserWindow({
    width: 1600, height: 950, show: false, title: "Atelier", backgroundColor: "#1e1f24",
    icon: path.join(__dirname, "icone.png"),
    webPreferences: { contextIsolation: true, nodeIntegration: false, spellcheck: false },
  });
  fenetre.maximize();
  fenetre.once("ready-to-show", () => fenetre.show());
  fenetre.loadURL(URL);
  // liens externes (Workshop, aide…) : navigateur habituel
  fenetre.webContents.setWindowOpenHandler(({ url }) => {
    if (!url.startsWith(URL) && !url.startsWith(`http://localhost:${PORT}`)) {
      shell.openExternal(url);
      return { action: "deny" };
    }
    return { action: "allow" };
  });
  fenetre.webContents.on("before-input-event", (e, inp) => {
    if (inp.type !== "keyDown") return;
    if (inp.key === "F5") { fenetre.webContents.reload(); e.preventDefault(); }
    if (inp.key === "F12") { fenetre.webContents.toggleDevTools(); e.preventDefault(); }
    if (inp.key === "F11") { fenetre.setFullScreen(!fenetre.isFullScreen()); e.preventDefault(); }
  });
  fenetre.on("close", async (e) => {
    if (onQuitte || !serveur) return;
    e.preventDefault();
    const occupes = await travailEnCours();
    if (occupes.length) {
      const r = dialog.showMessageBoxSync(fenetre, {
        type: "warning", buttons: ["Attendre", "Fermer quand même"], defaultId: 0, cancelId: 0, title: "Atelier",
        message: "Un travail est encore en cours : " + occupes.join(", ") + ".",
        detail: "Si tu fermes maintenant, il sera interrompu.",
      });
      if (r === 0) return;
    }
    onQuitte = true;
    fenetre.destroy();
  });
}

app.whenReady().then(async () => {
  Menu.setApplicationMenu(null);
  if (!(await demarreServeur())) return app.quit();
  creeFenetre();
});

app.on("window-all-closed", () => app.quit());
app.on("before-quit", () => {
  onQuitte = true;
  if (serveur) {
    // arrête Python et ce qu'il a lancé (Blender, compilation…)
    spawnSync("taskkill", ["/pid", String(serveur.pid), "/t", "/f"], { windowsHide: true });
  }
});
