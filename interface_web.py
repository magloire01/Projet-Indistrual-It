#!/usr/bin/env python3
"""Interface web de la maison connectée (un seul fichier, aucune dépendance en plus de ROS 2).

Écoute les trois capteurs du paquet maison_connecte :
  - /temperature   (sensor_msgs/Temperature)  -> Capteur_Temperature
  - /TopicDetFum   (std_msgs/Bool)            -> Detecteur_Fumee
  - /rfid/result   (std_msgs/String)          -> RFID  ("UID : x | ACCES AUTORISE")

Lancement :
    source install/setup.bash
    python3 interface_web.py            # puis ouvrir http://<ip-du-raspberry>:8080
    python3 interface_web.py --port 5000
"""

import argparse
import json
import threading
import time
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Temperature
from std_msgs.msg import Bool, String

TEMP_ALERTE = 30.0   # même seuil que Capteur_Temperature.py
HORS_LIGNE = 10.0    # secondes sans message -> capteur "hors ligne"

# ---------------------------------------------------------------------------
# Données partagées entre le nœud ROS 2 et le serveur web
# ---------------------------------------------------------------------------

lock = threading.Lock()
donnees = {
    "temperature": {"valeur": None, "vu": None, "historique": deque(maxlen=60)},
    "fumee": {"detectee": None, "vu": None, "depuis": None},
    "rfid": {"uid": None, "autorise": None, "vu": None, "historique": deque(maxlen=8)},
    "journal": deque(maxlen=30),
}


def heure():
    return datetime.now().strftime("%H:%M:%S")


def journal(type_, texte, niveau="info"):
    donnees["journal"].appendleft({"heure": heure(), "type": type_, "texte": texte, "niveau": niveau})


class InterfaceWeb(Node):
    def __init__(self):
        super().__init__("interface_web")
        self.create_subscription(Temperature, "/temperature", self.cb_temperature, 10)
        self.create_subscription(Bool, "/TopicDetFum", self.cb_fumee, 10)
        self.create_subscription(String, "/rfid/result", self.cb_rfid, 10)
        self.get_logger().info("Interface web : ecoute /temperature, /TopicDetFum, /rfid/result")

    def cb_temperature(self, msg):
        t = round(float(msg.temperature), 1)
        with lock:
            d = donnees["temperature"]
            if t > TEMP_ALERTE and (d["valeur"] is None or d["valeur"] <= TEMP_ALERTE):
                journal("temp", f"Température élevée : {t} °C", "alerte")
            d["valeur"], d["vu"] = t, time.time()
            d["historique"].append({"h": heure(), "v": t})

    def cb_fumee(self, msg):
        f = bool(msg.data)
        with lock:
            d = donnees["fumee"]
            if f != d["detectee"]:
                journal("fumee", "FUMÉE DÉTECTÉE" if f else "Aucune fumée", "danger" if f else "ok")
                d["depuis"] = heure()
            d["detectee"], d["vu"] = f, time.time()

    def cb_rfid(self, msg):
        partie_uid, _, resultat = msg.data.partition("|")
        uid = partie_uid.split(":", 1)[-1].strip() or msg.data.strip()
        ok = "AUTORISE" in resultat.upper()
        with lock:
            d = donnees["rfid"]
            d["uid"], d["autorise"], d["vu"] = uid, ok, time.time()
            d["historique"].appendleft({"heure": heure(), "uid": uid, "autorise": ok})
            journal("rfid", f"Badge {uid} — accès {'autorisé' if ok else 'refusé'}", "ok" if ok else "danger")


def etat_json():
    maintenant = time.time()

    def en_ligne(vu):
        return vu is not None and maintenant - vu < HORS_LIGNE

    with lock:
        t, f, r = donnees["temperature"], donnees["fumee"], donnees["rfid"]
        return json.dumps({
            "heure": heure(),
            "temperature": {"valeur": t["valeur"], "en_ligne": en_ligne(t["vu"]),
                            "alerte": t["valeur"] is not None and t["valeur"] > TEMP_ALERTE,
                            "seuil": TEMP_ALERTE, "historique": list(t["historique"])},
            "fumee": {"detectee": f["detectee"], "en_ligne": en_ligne(f["vu"]), "depuis": f["depuis"]},
            "rfid": {"uid": r["uid"], "autorise": r["autorise"], "historique": list(r["historique"]),
                     "dernier": datetime.fromtimestamp(r["vu"]).strftime("%H:%M:%S") if r["vu"] else None},
            "journal": list(donnees["journal"]),
        })


# ---------------------------------------------------------------------------
# Page web (HTML + CSS + JS intégrés)
# ---------------------------------------------------------------------------

PAGE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Maison connectée — Capteurs</title>
<style>
  :root{
    --bg:#0b1020; --card:#131a2e; --card2:#18213a; --line:#243055;
    --txt:#e8ecf8; --muted:#8b95b5; --accent:#5b8cff;
    --ok:#2ecc8f; --warn:#ffb547; --danger:#ff5468;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:"Segoe UI",system-ui,-apple-system,Roboto,sans-serif;background:
       radial-gradient(1200px 600px at 10% -10%,#1b2a5a55,transparent),
       radial-gradient(900px 500px at 110% 10%,#3a1b5a44,transparent),var(--bg);
       color:var(--txt);min-height:100vh;padding:28px}
  header{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;margin-bottom:26px}
  h1{font-size:26px;font-weight:700;letter-spacing:.3px}
  h1 span{color:var(--accent)}
  .sous{color:var(--muted);font-size:14px;margin-top:4px}
  .etat{display:flex;align-items:center;gap:10px;background:var(--card);border:1px solid var(--line);
        padding:10px 16px;border-radius:999px;font-size:14px}
  .point{width:10px;height:10px;border-radius:50%;background:var(--muted)}
  .point.on{background:var(--ok);box-shadow:0 0 0 0 #2ecc8f88;animation:pulse 2s infinite}
  .point.off{background:var(--danger)}
  @keyframes pulse{70%{box-shadow:0 0 0 10px #2ecc8f00}100%{box-shadow:0 0 0 0 #2ecc8f00}}
  #bandeau{display:none;background:linear-gradient(90deg,#ff5468,#ff7a54);color:#fff;font-weight:700;
           padding:14px 20px;border-radius:14px;margin-bottom:22px;animation:clign 1s infinite alternate}
  @keyframes clign{from{opacity:1}to{opacity:.65}}
  .grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:22px}
  .carte{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--line);
         border-radius:20px;padding:24px;position:relative;overflow:hidden;transition:border-color .3s}
  .carte.danger{border-color:var(--danger);box-shadow:0 0 30px #ff546833}
  .carte.alerte{border-color:var(--warn)}
  .tete{display:flex;justify-content:space-between;align-items:center;margin-bottom:18px}
  .titre{display:flex;align-items:center;gap:12px;font-weight:600;font-size:16px}
  .icone{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;font-size:20px;background:#5b8cff22}
  .badge{font-size:12px;padding:4px 10px;border-radius:999px;background:#ffffff10;color:var(--muted)}
  .badge.ok{background:#2ecc8f22;color:var(--ok)} .badge.danger{background:#ff546822;color:var(--danger)}
  .badge.alerte{background:#ffb54722;color:var(--warn)}
  .valeur{font-size:56px;font-weight:700;line-height:1}
  .valeur small{font-size:22px;color:var(--muted);font-weight:500}
  .info{color:var(--muted);font-size:13px;margin-top:8px}
  .jauge{height:8px;background:#ffffff10;border-radius:99px;margin:18px 0 6px;overflow:hidden}
  .jauge div{height:100%;width:0;border-radius:99px;background:linear-gradient(90deg,#5b8cff,#2ecc8f,#ffb547,#ff5468);
             background-size:300px 100%;transition:width .6s}
  svg.courbe{width:100%;height:70px;margin-top:12px}
  .fumee{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:6px 0}
  .rond{width:130px;height:130px;border-radius:50%;display:grid;place-items:center;font-size:46px;
        background:#2ecc8f1a;border:3px solid var(--ok);transition:all .4s}
  .rond.danger{background:#ff54682a;border-color:var(--danger);animation:alarme .8s infinite alternate}
  .rond.inconnu{background:#ffffff08;border-color:var(--line)}
  @keyframes alarme{to{transform:scale(1.07);box-shadow:0 0 40px #ff546888}}
  .fumee .txt{font-size:22px;font-weight:700;margin-top:16px}
  .uid{font-family:Consolas,monospace;font-size:28px;font-weight:700;letter-spacing:1px;margin:6px 0}
  .acces{display:inline-block;font-weight:700;padding:8px 16px;border-radius:12px;margin-top:8px}
  .acces.ok{background:#2ecc8f22;color:var(--ok)} .acces.danger{background:#ff546822;color:var(--danger)}
  ul{list-style:none}
  .liste li{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-top:1px solid var(--line);font-size:13px}
  .liste li:first-child{border-top:none}
  .liste .m{color:var(--muted)}
  .vert{color:var(--ok)} .rouge{color:var(--danger)}
  .journal{margin-top:22px}
  .journal li{display:grid;grid-template-columns:80px 10px 1fr;gap:12px;align-items:center;padding:10px 0;
              border-top:1px solid var(--line);font-size:14px}
  .journal li:first-child{border-top:none}
  .journal .p{width:10px;height:10px;border-radius:50%;background:var(--accent)}
  .journal .p.ok{background:var(--ok)} .journal .p.danger{background:var(--danger)} .journal .p.alerte{background:var(--warn)}
  .vide{color:var(--muted);font-size:13px;padding:8px 0}
  footer{color:var(--muted);font-size:12px;text-align:center;margin-top:26px}
</style>
</head>
<body>
<header>
  <div>
    <h1>Maison <span>connectée</span></h1>
    <p class="sous">Capteurs ROS 2 en temps réel — température, fumée, RFID</p>
  </div>
  <div class="etat"><span class="point" id="connexion"></span><span id="connexion-txt">Connexion…</span> · <span id="horloge">--:--:--</span></div>
</header>

<div id="bandeau">🔥 ALERTE : FUMÉE DÉTECTÉE — vérifiez immédiatement la maison</div>

<section class="grille">
  <article class="carte" id="c-temp">
    <div class="tete">
      <div class="titre"><div class="icone">🌡️</div>Température</div>
      <span class="badge" id="b-temp">en attente</span>
    </div>
    <div class="valeur" id="v-temp">--<small> °C</small></div>
    <div class="jauge"><div id="j-temp"></div></div>
    <p class="info">Capteur DHT11 · seuil d'alerte <span id="seuil">30</span> °C · min <span id="t-min">--</span> / max <span id="t-max">--</span></p>
    <svg class="courbe" id="courbe" viewBox="0 0 300 70" preserveAspectRatio="none"></svg>
  </article>

  <article class="carte" id="c-fumee">
    <div class="tete">
      <div class="titre"><div class="icone">💨</div>Détecteur de fumée</div>
      <span class="badge" id="b-fumee">en attente</span>
    </div>
    <div class="fumee">
      <div class="rond inconnu" id="rond">❔</div>
      <div class="txt" id="v-fumee">En attente…</div>
      <p class="info" id="i-fumee">Aucune donnée reçue</p>
    </div>
  </article>

  <article class="carte" id="c-rfid">
    <div class="tete">
      <div class="titre"><div class="icone">🔑</div>Lecteur RFID</div>
      <span class="badge" id="b-rfid">en attente</span>
    </div>
    <p class="info">Dernier badge</p>
    <div class="uid" id="v-uid">—</div>
    <span class="acces" id="v-acces" style="display:none"></span>
    <p class="info" id="i-rfid">Passez un badge devant le lecteur</p>
    <ul class="liste" id="l-rfid" style="margin-top:14px"></ul>
  </article>
</section>

<section class="carte journal">
  <div class="tete"><div class="titre"><div class="icone">📋</div>Journal des événements</div></div>
  <ul id="journal"><li class="vide">Aucun événement pour le moment</li></ul>
</section>

<footer>Projet Industrial IT · Next Factory</footer>

<script>
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

function badge(el, txt, cls){ el.textContent = txt; el.className = "badge " + (cls || ""); }

function courbe(hist){
  const svg = $("courbe");
  if (hist.length < 2){ svg.innerHTML = ""; return; }
  const v = hist.map(p => p.v), min = Math.min(...v) - 0.5, max = Math.max(...v) + 0.5;
  const pts = v.map((y, i) => [i * 300 / (v.length - 1), 65 - (y - min) / (max - min) * 60]);
  const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1)).join(" ");
  svg.innerHTML = `<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#5b8cff" stop-opacity=".45"/><stop offset="1" stop-color="#5b8cff" stop-opacity="0"/></linearGradient></defs>
    <path d="${d} L300 70 L0 70 Z" fill="url(#g)"/>
    <path d="${d}" fill="none" stroke="#5b8cff" stroke-width="2.5" vector-effect="non-scaling-stroke"/>`;
  $("t-min").textContent = Math.min(...v).toFixed(1);
  $("t-max").textContent = Math.max(...v).toFixed(1);
}

function afficher(d){
  // Température
  const t = d.temperature;
  $("seuil").textContent = t.seuil;
  if (t.valeur !== null){
    $("v-temp").innerHTML = t.valeur.toFixed(1) + "<small> °C</small>";
    $("j-temp").style.width = Math.max(0, Math.min(100, t.valeur / 50 * 100)) + "%";
    $("j-temp").style.backgroundPosition = "0 0";
  }
  if (!t.en_ligne) badge($("b-temp"), t.valeur === null ? "en attente" : "hors ligne", "alerte");
  else if (t.alerte) badge($("b-temp"), "élevée", "alerte");
  else badge($("b-temp"), "normal", "ok");
  $("c-temp").className = "carte" + (t.alerte ? " alerte" : "");
  courbe(t.historique);

  // Fumée
  const f = d.fumee, rond = $("rond");
  if (f.detectee === null){
    rond.className = "rond inconnu"; rond.textContent = "❔";
  } else if (f.detectee){
    rond.className = "rond danger"; rond.textContent = "🔥";
    $("v-fumee").textContent = "FUMÉE DÉTECTÉE"; $("v-fumee").className = "txt rouge";
    $("i-fumee").textContent = "Depuis " + f.depuis;
  } else {
    rond.className = "rond"; rond.textContent = "✅";
    $("v-fumee").textContent = "Air sain"; $("v-fumee").className = "txt vert";
    $("i-fumee").textContent = "Aucune fumée depuis " + f.depuis;
  }
  if (!f.en_ligne) badge($("b-fumee"), f.detectee === null ? "en attente" : "hors ligne", "alerte");
  else badge($("b-fumee"), f.detectee ? "alarme" : "normal", f.detectee ? "danger" : "ok");
  $("c-fumee").className = "carte" + (f.detectee ? " danger" : "");
  $("bandeau").style.display = f.detectee ? "block" : "none";

  // RFID
  const r = d.rfid, acc = $("v-acces");
  if (r.uid){
    $("v-uid").textContent = r.uid;
    acc.style.display = "inline-block";
    acc.textContent = r.autorise ? "✔ ACCÈS AUTORISÉ" : "✖ ACCÈS REFUSÉ";
    acc.className = "acces " + (r.autorise ? "ok" : "danger");
    $("i-rfid").textContent = "Lu à " + r.dernier;
    badge($("b-rfid"), r.autorise ? "autorisé" : "refusé", r.autorise ? "ok" : "danger");
  }
  $("l-rfid").innerHTML = r.historique.slice(1).map(b =>
    `<li><span>${esc(b.uid)}</span><span class="${b.autorise ? "vert" : "rouge"}">${b.autorise ? "autorisé" : "refusé"}</span><span class="m">${b.heure}</span></li>`).join("");

  // Journal
  $("journal").innerHTML = d.journal.length ? d.journal.map(e =>
    `<li><span class="m">${e.heure}</span><span class="p ${e.niveau}"></span><span>${esc(e.texte)}</span></li>`).join("")
    : '<li class="vide">Aucun événement pour le moment</li>';
}

async function rafraichir(){
  try {
    const res = await fetch("/api/donnees", {cache: "no-store"});
    const d = await res.json();
    afficher(d);
    $("connexion").className = "point on"; $("connexion-txt").textContent = "Connecté";
    $("horloge").textContent = d.heure;
  } catch (e) {
    $("connexion").className = "point off"; $("connexion-txt").textContent = "Serveur injoignable";
  }
}
rafraichir();
setInterval(rafraichir, 1000);
</script>
</body>
</html>
"""


class Serveur(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/api/donnees"):
            corps, type_ = etat_json().encode("utf-8"), "application/json; charset=utf-8"
        elif self.path in ("/", "/index.html"):
            corps, type_ = PAGE.encode("utf-8"), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *args):  # pas de log à chaque requête
        pass


def main(args=None):
    parser = argparse.ArgumentParser(description="Interface web des capteurs ROS 2")
    parser.add_argument("--port", type=int, default=8080)
    opts, _ = parser.parse_known_args(args)

    rclpy.init()
    node = InterfaceWeb()
    threading.Thread(target=rclpy.spin, args=(node,), daemon=True).start()

    serveur = ThreadingHTTPServer(("0.0.0.0", opts.port), Serveur)
    node.get_logger().info(f"Interface web disponible sur http://0.0.0.0:{opts.port}")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
