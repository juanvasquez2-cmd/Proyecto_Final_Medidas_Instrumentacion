/* app.js - Lógica de la HMI.
 * Lee el objeto DATOS (hmi/datos_simulados.js, generado por Python) y lo reproduce
 * muestra a muestra como si llegara desde la DAQ. No recalcula el diagnóstico:
 * muestra el que el software de procesamiento obtuvo a partir de las mediciones. */
"use strict";

const D = DATOS;
const U = D.meta.umbrales;
const VARS = [
  { tag: "VT-101", disp: "VI-101", alm: "VAH-101", nombre: "Vibración rodamiento", corto: "Vibración", uni: "mm/s", dec: 2, min: 0, max: 10 },
  { tag: "IT-102", disp: "II-102", alm: "IAH-102", nombre: "Corriente motor", corto: "Corriente", uni: "A", dec: 2, min: 0, max: 16 },
  { tag: "PDT-103", disp: "PDI-103", alm: "PDAH-103", nombre: "dP filtro F-101", corto: "dP filtro", uni: "Pa", dec: 0, min: 0, max: 700 },
  { tag: "TT-104", disp: "TI-104", alm: "TAH-104", nombre: "Temp. rodamiento", corto: "Temperatura", uni: "°C", dec: 1, min: 20, max: 100 },
];
const NIVEL = { NORMAL: 0, ADVERTENCIA: 1, ALARMA: 2 };
const N = D.escenarios.normal.t_min.length;

let esc = "normal", k = 0, timer = null;
const reconocidas = new Set();
const $ = (id) => document.getElementById(id);
const fmt = (v, d) => Number(v).toLocaleString("es-CO", { minimumFractionDigits: d, maximumFractionDigits: d });
const E = () => D.escenarios[esc];
const hora = (i) => { const s = i * D.meta.paso_s; return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };

/* ---------------------- símbolos de prioridad -------------------------- */
function iconoSVG(sev, tam = 20) {
  if (sev === "ALARMA")
    return `<svg width="${tam}" height="${tam}" viewBox="0 0 20 20"><rect x="1" y="1" width="18" height="18" fill="#d0021b" stroke="#000"/><text x="10" y="15" font-size="13" font-weight="700" text-anchor="middle" fill="#fff">1</text></svg>`;
  if (sev === "ADVERTENCIA")
    return `<svg width="${tam}" height="${tam}" viewBox="0 0 20 20"><polygon points="10,1 19,19 1,19" fill="#f2b200" stroke="#000"/><text x="10" y="17" font-size="12" font-weight="700" text-anchor="middle" fill="#000">2</text></svg>`;
  return `<svg width="${tam}" height="${tam}" viewBox="0 0 20 20"><circle cx="10" cy="10" r="8" fill="none" stroke="#777" stroke-width="2"/></svg>`;
}

/* ------------------------- cajas del sinóptico ------------------------- */
function dibujarCaja(v, valor, sev, parpadea) {
  const g = $("caja-" + v.tag);
  g.setAttribute("class", "caja" + (sev === "ALARMA" ? " alarma" : sev === "ADVERTENCIA" ? " adv" : ""));
  let ind = "";
  if (sev !== "NORMAL") {
    const txt = sev === "ALARMA" ? "ALARMA" : "ADVERT.";
    ind = `<g class="ind-alarma ${parpadea ? "parpadeo" : ""}">${iconoSVG(sev, 20).replace("<svg", "<svg x='136' y='6'")}
           <text x="146" y="43" fill="${sev === "ALARMA" ? "#d0021b" : "#7a5a00"}">${txt}</text></g>`;
  }
  g.innerHTML = `<rect class="fondo" width="172" height="50" rx="2"/>
    <text class="tag" x="6" y="14">${v.disp} · ${v.corto}</text>
    <text class="val" x="6" y="40">${fmt(valor, v.dec)}</text>
    <text class="uni" x="112" y="40" text-anchor="end">${v.uni}</text>${ind}`;
}

/* --------------------- barras analógicas (ISA-101) --------------------- */
function dibujarBarras(i) {
  const e = E();
  $("barras").innerHTML = VARS.map((v) => {
    const val = e.medidas[v.tag][i];
    const pos = (x) => Math.max(0, Math.min(100, (100 * (x - v.min)) / (v.max - v.min)));
    const u = U[v.disp];
    let normal, marcas;
    if (v.tag === "IT-102") {          // banda normal: ±5 % de la línea base
      const b = D.meta.linea_base.i_rms;
      normal = [pos(0.95 * b), pos(1.05 * b)];
      marcas = `<div class="marca" style="left:${pos(u.adv)}%" title="H"></div><div class="marca hh" style="left:${pos(u.alarma)}%" title="HH"></div>`;
    } else {
      normal = [pos(v.min), pos(u.adv)];
      marcas = `<div class="marca" style="left:${pos(u.adv)}%" title="Advertencia"></div><div class="marca hh" style="left:${pos(u.alarma)}%" title="Alarma"></div>`;
    }
    return `<div class="barra"><span>${v.corto}</span>
      <div class="pista"><div class="normal" style="left:${normal[0]}%;width:${normal[1] - normal[0]}%"></div>${marcas}
      <div class="puntero" style="left:${pos(val)}%"></div></div>
      <span class="txt">${fmt(val, v.dec)} ${v.uni}</span></div>`;
  }).join("") + `<p class="nota">Zona sombreada = rango normal; marcas = advertencia y alarma.</p>`;
}

/* ---------------------------- gráficas --------------------------------- */
function lienzo(id) {
  const c = $(id), r = window.devicePixelRatio || 1;
  const w = c.clientWidth, h = c.clientHeight;
  c.width = w * r; c.height = h * r;
  const ctx = c.getContext("2d"); ctx.scale(r, r);
  ctx.clearRect(0, 0, w, h);
  return { ctx, w, h };
}

function ejes(ctx, w, h, m, xr, yr, titulo, xlab, nx = 6, ny = 4) {
  ctx.strokeStyle = "#d4d4d4"; ctx.fillStyle = "#555"; ctx.font = "10px Segoe UI, Arial"; ctx.lineWidth = 1;
  const X = (x) => m.l + ((x - xr[0]) / (xr[1] - xr[0])) * (w - m.l - m.r);
  const Y = (y) => h - m.b - ((y - yr[0]) / (yr[1] - yr[0])) * (h - m.t - m.b);
  for (let j = 0; j <= ny; j++) {
    const y = yr[0] + (j * (yr[1] - yr[0])) / ny;
    ctx.beginPath(); ctx.moveTo(m.l, Y(y)); ctx.lineTo(w - m.r, Y(y)); ctx.stroke();
    ctx.textAlign = "right"; ctx.fillText(fmt(y, Math.abs(yr[1] - yr[0]) < 10 ? 1 : 0), m.l - 3, Y(y) + 3);
  }
  for (let j = 0; j <= nx; j++) {
    const x = xr[0] + (j * (xr[1] - xr[0])) / nx;
    ctx.beginPath(); ctx.moveTo(X(x), m.t); ctx.lineTo(X(x), h - m.b); ctx.stroke();
    ctx.textAlign = "center"; ctx.fillText(fmt(x, 0), X(x), h - m.b + 12);
  }
  ctx.fillStyle = "#222"; ctx.font = "600 11px Segoe UI, Arial"; ctx.textAlign = "left";
  ctx.fillText(titulo, m.l, 12);
  ctx.fillStyle = "#666"; ctx.font = "10px Segoe UI, Arial"; ctx.textAlign = "right";
  ctx.fillText(xlab, w - m.r, h - 2);
  return { X, Y };
}

function limite(ctx, X, Y, xr, y, etiqueta) {
  ctx.save(); ctx.setLineDash([5, 3]); ctx.strokeStyle = "#666"; ctx.beginPath();
  ctx.moveTo(X(xr[0]), Y(y)); ctx.lineTo(X(xr[1]), Y(y)); ctx.stroke(); ctx.restore();
  ctx.fillStyle = "#444"; ctx.textAlign = "right"; ctx.fillText(etiqueta, X(xr[1]) - 2, Y(y) - 3);
}

function tendencia(v, i) {
  const { ctx, w, h } = lienzo("tend-" + v.tag);
  const e = E(), y = e.medidas[v.tag];
  const u = U[v.disp];
  let yr;
  if (v.tag === "IT-102") { const b = D.meta.linea_base.i_rms; yr = [Math.floor(b - 1.5), Math.ceil(b + 1)]; }
  else yr = [v.min, v.max];
  const xr = [0, 60], m = { l: 36, r: 8, t: 18, b: 22 };
  const { X, Y } = ejes(ctx, w, h, m, xr, yr, `${v.disp} ${v.corto} [${v.uni}]`, "min", 6, 4);
  if (v.tag !== "IT-102") { limite(ctx, X, Y, xr, u.adv, "H"); limite(ctx, X, Y, xr, u.alarma, "HH"); }
  else limite(ctx, X, Y, xr, 0.95 * D.meta.linea_base.i_rms, "Baja (−5 % base)");
  ctx.strokeStyle = "#3d5a80"; ctx.lineWidth = 1.6; ctx.beginPath();
  for (let j = 0; j <= i; j++) {
    const yy = Math.max(yr[0], Math.min(yr[1], y[j]));
    j ? ctx.lineTo(X(e.t_min[j]), Y(yy)) : ctx.moveTo(X(e.t_min[j]), Y(yy));
  }
  ctx.stroke();
  ctx.fillStyle = "#1c2f4a"; ctx.beginPath(); ctx.arc(X(e.t_min[i]), Y(Math.max(yr[0], Math.min(yr[1], y[i]))), 3, 0, 7); ctx.fill();
}

function espectroActual(i) {
  const lista = E().espectros;
  let s = lista[0];
  for (const x of lista) if (x.k <= i) s = x;
  return s;
}

function dibujarEspectros(i) {
  const s = espectroActual(i), df = D.meta.df_Hz;
  let { ctx, w, h } = lienzo("espVib");
  const vmax = Math.max(4, 4 * Math.ceil(Math.max(...s.vib) * 1.15 / 4));
  let xr = [0, 450], m = { l: 36, r: 10, t: 18, b: 24 };
  let a = ejes(ctx, w, h, m, xr, [0, vmax], `Velocidad pico [mm/s] · t = ${fmt(E().t_min[s.k], 1)} min`, "f [Hz]", 9, 4);
  ctx.strokeStyle = "#3d5a80"; ctx.lineWidth = 1.2; ctx.beginPath();
  s.vib.forEach((v, j) => { const f = j * df; if (f <= 450) j ? ctx.lineTo(a.X(f), a.Y(v)) : ctx.moveTo(a.X(f), a.Y(v)); });
  ctx.stroke();
  const fr = D.meta.fr_Hz, fo = D.meta.rodamiento.BPFO;
  const marcas = [[fr, "1X", 10], [fo, "BPFO", 10], [2 * fo, "2×", 10], [3 * fo, "3×", 10], [4 * fo, "4×", 10]];
  const marcar = (aa) => marcas.forEach(([f, t, dy]) => { ctx.fillStyle = "#444"; ctx.textAlign = "center"; ctx.fillText(t, aa.X(f), m.t + dy); });
  marcar(a);

  ({ ctx, w, h } = lienzo("espEnv"));
  const emax = Math.max(0.5, Math.ceil(Math.max(...s.env) * 1.15));
  a = ejes(ctx, w, h, m, xr, [0, emax], "Envolvente [m/s²]", "f [Hz]", 9, 4);
  ctx.strokeStyle = "#3d5a80"; ctx.lineWidth = 1.2; ctx.beginPath();
  s.env.forEach((v, j) => { const f = j * df; j ? ctx.lineTo(a.X(f), a.Y(v)) : ctx.moveTo(a.X(f), a.Y(v)); });
  ctx.stroke();
  marcar(a);

  ({ ctx, w, h } = lienzo("senalVib"));
  const lim = Math.max(1, Math.ceil(Math.max(...s.a_cruda.map(Math.abs)) * 1.1));
  a = ejes(ctx, w, h, m, [0, 100], [-lim, lim], "Aceleración [m/s²]", "t [ms]", 10, 4);
  [[s.a_cruda, "#9a9a9a", 1], [s.a_filt, "#3d5a80", 1.6]].forEach(([y, c, lw]) => {
    ctx.strokeStyle = c; ctx.lineWidth = lw; ctx.beginPath();
    y.forEach((v, j) => (j ? ctx.lineTo(a.X((j * 100) / y.length), a.Y(v)) : ctx.moveTo(a.X(0), a.Y(v))));
    ctx.stroke();
  });

  ({ ctx, w, h } = lienzo("espCor"));
  xr = [0, 200];
  a = ejes(ctx, w, h, m, xr, [-100, 0], "Amplitud [dB re. fundamental]", "f [Hz]", 10, 5);
  ctx.strokeStyle = "#3d5a80"; ctx.lineWidth = 1.2; ctx.beginPath();
  s.cor.forEach((v, j) => { const f = j * df; j ? ctx.lineTo(a.X(f), a.Y(Math.max(-100, v))) : ctx.moveTo(a.X(f), a.Y(v)); });
  ctx.stroke();
  ctx.fillStyle = "#444"; ctx.textAlign = "center"; ctx.fillText("60 Hz", a.X(60), m.t + 10); ctx.fillText("180 Hz", a.X(180), m.t + 10);
}

/* ------------------------------ alarmas -------------------------------- */
function construirAlarmas(hasta) {
  const e = E(), lista = [];
  const desc = { ADVERTENCIA: "alta", ALARMA: "muy alta" };
  for (const v of VARS) {
    let prev = "NORMAL";
    for (let i = 0; i <= hasta; i++) {
      const s = e.estados[i][v.disp];
      if (NIVEL[s] > NIVEL[prev]) {
        const id = `${esc}|${v.alm}|${s}|${i}`;
        lista.push({ id, i, tag: s === "ALARMA" ? v.alm.replace("-", "H-") : v.alm, var: v, sev: s,
                     desc: `${v.nombre} ${desc[s]}`, valor: e.medidas[v.tag][i], activa: true, fin: null });
      }
      if (NIVEL[s] < NIVEL[prev]) lista.filter((a) => a.var === v && a.activa && NIVEL[a.sev] > NIVEL[s]).forEach((a) => { a.activa = false; a.fin = i; });
      prev = s;
    }
  }
  lista.forEach((a) => (a.reconocida = reconocidas.has(a.id)));
  return lista.sort((a, b) => b.i - a.i);
}

function filaAlarma(a, completa) {
  const estado = a.activa ? (a.reconocida ? "Activa, reconocida" : "Activa, sin reconocer") : `Normalizada ${hora(a.fin)}`;
  const parp = a.activa && !a.reconocida ? "parpadeo" : "";
  const prio = a.sev === "ALARMA" ? "1 - Alta" : "2 - Media";
  const extra = completa ? `<td class="num">${fmt(a.valor, a.var.dec)} ${a.var.uni}</td>` : "";
  const btn = completa ? `<td>${a.activa && !a.reconocida ? `<button class="ctrl peq" data-ack="${a.id}">Reconocer</button>` : ""}</td>` : "";
  return `<tr><td class="${parp}">${iconoSVG(a.sev, 16)}</td><td>${hora(a.i)}</td><td><strong>${a.tag}</strong></td>
    <td>${a.desc}</td>${extra}<td class="prio">${prio}</td><td>${estado}</td>${btn}</tr>`;
}

/* ---------------------------- tablas ----------------------------------- */
function tablaIndicadores(i) {
  const e = E(), ind = e.indicadores, b = D.meta.linea_base;
  const filas = [
    ["Velocidad de vibración global (10-1000 Hz)", fmt(e.medidas["VT-101"][i], 2) + " mm/s RMS", "ISO 14694 BV-3: 4,5 / 7,1"],
    ["Zona de severidad ISO 20816-3 (Grupo 3, rígido)", "Zona " + ind.zona[i], "A/B " + fmt(D.meta.zonas_iso20816[0], 1) + " · B/C " + fmt(D.meta.zonas_iso20816[1], 1) + " · C/D " + fmt(D.meta.zonas_iso20816[2], 1) + " mm/s"],
    ["SNR de vibración (picos vs. resto, 10-1000 Hz)", fmt(ind.snr_v[i], 1) + " dB", "-"],
    ["Amplitud en BPFO (" + fmt(D.meta.rodamiento.BPFO, 2) + " Hz)", fmt(ind.a_bpfo[i], 2) + " mm/s pico", "firma de pista exterior"],
    ["Pico BPFO en la envolvente", fmt(ind.bpfo_env_db[i], 1) + " dB sobre el piso", "≥ 15 dB → impactos de rodamiento"],
    ["Curtosis (banda 2-5 kHz)", fmt(ind.curtosis[i], 2), "sano ≈ 3 · ≥ 4 → señal impulsiva"],
    ["Factor de cresta", fmt(ind.cresta[i], 2), "-"],
    ["Amplitud 1X", fmt(ind.a1x[i], 2) + " mm/s pico", "giro normal"],
    ["Velocidad de giro estimada", fmt(ind.fr[i], 2) + " Hz (" + fmt(ind.fr[i] * 60, 0) + " rpm)", "Δf = 0,5 Hz"],
    ["Corriente RMS", fmt(e.medidas["IT-102"][i], 2) + " A", `base ${fmt(b.i_rms, 2)} A · nominal 13 A`],
    ["Corriente respecto a la línea base", fmt(100 * (e.medidas["IT-102"][i] / b.i_rms - 1), 1) + " %", "< −5 % → caudal reducido"],
    ["Distorsión armónica de corriente (THD)", fmt(ind.thd[i], 2) + " %", "referencia < 5 %"],
    ["SNR de corriente", fmt(ind.snr_i[i], 1) + " dB", "-"],
    ["dP del filtro", fmt(e.medidas["PDT-103"][i], 0) + " Pa", "350 / 450 Pa"],
    ["Pendiente de dP (últimos 5 min)", fmt(ind.dpdt[i], 2) + " Pa/min", "tendencia de colmatación"],
    ["Temperatura del rodamiento", fmt(e.medidas["TT-104"][i], 1) + " °C", "75 / 85 °C"],
    ["Pendiente de temperatura", fmt(ind.dTdt[i], 3) + " °C/min", "-"],
  ];
  $("tablaInd").innerHTML = "<tr><th>Indicador</th><th>Valor</th><th>Criterio</th></tr>" +
    filas.map((f) => `<tr><td>${f[0]}</td><td class="num">${f[1]}</td><td>${f[2]}</td></tr>`).join("");
}

function tablaComparacion() {
  const cab = "<tr><th>Escenario</th><th>Vib. mm/s</th><th>Zona</th><th>BPFO dB</th><th>Curtosis</th><th>I [A]</th><th>dP [Pa]</th><th>T [°C]</th><th>Diagnóstico</th></tr>";
  $("tablaComp").innerHTML = cab + Object.values(D.escenarios).map((e) => {
    const n = e.t_min.length - 1, d = e.diagnostico[n];
    return `<tr><td>${e.nombre}</td><td class="num">${fmt(e.medidas["VT-101"][n], 2)}</td><td>${e.indicadores.zona[n]}</td>
      <td class="num">${fmt(e.indicadores.bpfo_env_db[n], 0)}</td><td class="num">${fmt(e.indicadores.curtosis[n], 1)}</td>
      <td class="num">${fmt(e.medidas["IT-102"][n], 2)}</td>
      <td class="num">${fmt(e.medidas["PDT-103"][n], 0)}</td><td class="num">${fmt(e.medidas["TT-104"][n], 1)}</td>
      <td>${iconoSVG(d.severidad, 14)} ${d.codigo}</td></tr>`;
  }).join("");
}

function tablaInstrumentos() {
  const rango = { "VT-101": "±50 g (0,5-10 kHz)", "IT-102": "0-30 A (1 V)", "PDT-103": "0-1250 Pa (4-20 mA)", "TT-104": "0-150 °C (4-20 mA)" };
  const acond = { "VT-101": "482C05 (ICP, ×1) + antialias Sallen-Key 6 kHz", "IT-102": "Burden interno, entrada directa", "PDT-103": "Shunt 250 Ω + seguidor + Sallen-Key 10,7 Hz + digital 2 Hz", "TT-104": "Shunt 250 Ω + seguidor + Sallen-Key 10,7 Hz + digital 2 Hz" };
  $("tablaInst").innerHTML = "<tr><th>Tag</th><th>Variable</th><th>Instrumento</th><th>Rango</th><th>Acondicionamiento</th><th>DAQ</th><th>Modo</th><th>Rango DAQ</th></tr>" +
    VARS.map((v) => {
      const s = D.meta.sensores[v.tag], c = D.meta.daq.canales[v.tag];
      return `<tr><td><strong>${v.tag}</strong></td><td>${s.variable}</td><td>${s.modelo}</td><td>${rango[v.tag]}</td>
        <td>${acond[v.tag]}</td><td>${c.ai}</td><td>${c.modo}</td><td>±${c.rango_V} V</td></tr>`;
    }).join("");
  $("infoDatos").textContent = `Datos generados el ${D.meta.generado} · ${N} muestras por escenario · DAQ a ${D.meta.daq.fs_Hz} S/s por canal · línea base de corriente ${fmt(D.meta.linea_base.i_rms, 2)} A.`;
}

/* -------------------------- actualización ------------------------------ */
function actualizar() {
  const e = E();
  $("reloj").textContent = `t = ${fmt(e.t_min[k], 1)} min`;
  $("barra").value = k;
  const alarmas = construirAlarmas(k);
  const activas = alarmas.filter((a) => a.activa);
  const sinRec = new Set(activas.filter((a) => !a.reconocida).map((a) => a.var.tag));

  VARS.forEach((v) => dibujarCaja(v, e.medidas[v.tag][k], e.estados[k][v.disp], sinRec.has(v.tag)));
  const peor = Math.max(NIVEL[e.estados[k]["VI-101"]], NIVEL[e.estados[k]["TI-104"]]);
  $("rodamiento").style.fill = peor === 2 ? "#e8a3ab" : peor === 1 ? "#f3dc8f" : "";
  dibujarBarras(k);

  const d = e.diagnostico[k];
  $("diagCaja").className = "diag" + (d.severidad === "ALARMA" ? " alarma" : d.severidad === "ADVERTENCIA" ? " adv" : "");
  $("diagIcono").innerHTML = iconoSVG(d.severidad, 22);
  $("diagSev").textContent = d.severidad === "NORMAL" ? "Sin anomalías" : d.severidad === "ALARMA" ? "ALARMA" : "ADVERTENCIA";
  $("diagTexto").textContent = d.texto;
  $("diagAccion").textContent = d.accion;
  $("diagOtros").innerHTML = (d.otros || []).map((o) => `<li>${o}</li>`).join("");

  VARS.forEach((v) => tendencia(v, k));
  const ind = e.indicadores;
  $("clave").innerHTML = [
    ["Zona ISO 20816-3 de vibración", "Zona " + ind.zona[k]],
    ["Pico BPFO en la envolvente", fmt(ind.bpfo_env_db[k], 0) + " dB"],
    ["Curtosis de vibración", fmt(ind.curtosis[k], 1)],
    ["Corriente vs. línea base", fmt(100 * (e.medidas["IT-102"][k] / D.meta.linea_base.i_rms - 1), 1) + " %"],
    ["Pendiente dP filtro", fmt(ind.dpdt[k], 1) + " Pa/min"],
  ].map((f) => `<tr><td>${f[0]}</td><td class="num">${f[1]}</td></tr>`).join("");
  $("alarmasActivas").innerHTML = activas.length ? activas.map((a) => filaAlarma(a, false)).join("")
    : `<tr><td></td><td colspan="5" class="nota">No hay alarmas activas</td></tr>`;
  $("registroAlarmas").innerHTML = alarmas.length ? alarmas.map((a) => filaAlarma(a, true)).join("")
    : `<tr><td></td><td colspan="7" class="nota">Sin eventos registrados</td></tr>`;
  const c = $("cuentaAlarmas");
  c.textContent = activas.length; c.className = "cuenta" + (activas.length ? " hay" : "");

  if ($("vista-detalle").classList.contains("activa")) { dibujarEspectros(k); tablaIndicadores(k); }
}

function paso() {
  if (k < N - 1) { k++; actualizar(); } else detener();
}
function reproducir() {
  if (timer) return detener();
  if (k >= N - 1) k = 0;
  timer = setInterval(paso, 1000 / Number($("velocidad").value));
  $("btnPlay").textContent = "Pausar";
}
function detener() { clearInterval(timer); timer = null; $("btnPlay").textContent = "Reproducir"; }

/* ----------------------------- eventos --------------------------------- */
$("btnPlay").onclick = reproducir;
$("btnReiniciar").onclick = () => { detener(); k = 0; actualizar(); };
$("velocidad").onchange = () => { if (timer) { detener(); reproducir(); } };
$("escenario").onchange = (ev) => { esc = ev.target.value; k = 0; detener(); actualizar(); };
$("barra").max = N - 1;
$("barra").oninput = (ev) => { k = Number(ev.target.value); actualizar(); };
$("btnReconocer").onclick = () => { construirAlarmas(k).forEach((a) => a.activa && reconocidas.add(a.id)); actualizar(); };
document.addEventListener("click", (ev) => {
  const id = ev.target.dataset && ev.target.dataset.ack;
  if (id) { reconocidas.add(id); actualizar(); }
});
document.querySelectorAll(".nav").forEach((b) => (b.onclick = () => {
  document.querySelectorAll(".nav").forEach((x) => x.classList.remove("activo"));
  document.querySelectorAll(".vista").forEach((x) => x.classList.remove("activa"));
  b.classList.add("activo");
  $("vista-" + b.dataset.vista).classList.add("activa");
  actualizar();
}));
window.addEventListener("resize", actualizar);

// estado inicial: permite abrir la HMI en un escenario y un instante desde la URL (?esc=filtro&k=300)
const qs = new URLSearchParams(location.search);
if (qs.get("esc") && D.escenarios[qs.get("esc")]) { esc = qs.get("esc"); $("escenario").value = esc; }
if (qs.get("k")) k = Math.min(N - 1, Number(qs.get("k")) || 0);
if (qs.get("vista")) document.querySelector(`.nav[data-vista="${qs.get("vista")}"]`)?.click();
$("com").classList.add("ok");
tablaComparacion(); tablaInstrumentos(); actualizar();
if (qs.get("auto")) reproducir();   // ?auto=1 inicia la reproducción automáticamente
