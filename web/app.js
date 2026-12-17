// La memoria económica: lo que hace la página del chat.
//
// Envía la pregunta al servidor local y va pintando las etapas que este avisa y, al final, la
// respuesta. Todo lo que llega se escribe con textContent: es texto de documentos y de un
// modelo, y nunca se interpreta como HTML.
//
// Publicada sin servidor, la página enseña las respuestas guardadas en muestra.json.

const hilo = document.getElementById("hilo");
const caja = document.getElementById("caja");
const campo = document.getElementById("pregunta");
const boton = document.getElementById("enviar");
const estado = document.getElementById("estado");
const selector = document.getElementById("modelo");
const exportar = document.getElementById("exportar");
const ficha = document.getElementById("ficha");
const fichaRotulo = document.getElementById("ficha-rotulo");
const fichaCuerpo = document.getElementById("ficha-cuerpo");
const fichaCerrar = document.getElementById("ficha-cerrar");

const PIDE = { cuantitativa: "pide cifras", cualitativa: "pide una explicación", mixta: "pide una explicación y cifras" };
const SIN_SERVIDOR = "No hay conexión con el servidor local. Arráncalo con «python src/5_servir.py» y vuelve a preguntar.";
const EN_CURSO = new Set(["leyendo", "buscando", "redactando"]);   // etapas que duran: se marcan mientras no llega la siguiente
const SUSTITUYE = { lectura: "leyendo", evidencias: "buscando" };  // etapa que llega → línea en curso que reemplaza
const sinMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)");

let ocupado = false;
let guardadas = null;      // en la muestra: pregunta → los avisos que envió el servidor
let abiertaDesde = null;   // la cita que abrió la ficha: al cerrarla, el foco vuelve a ella
const nombres = {};   // id de cada modelo → nombre con el que se enseña
const nombreDe = (modelo) => nombres[modelo] || modelo;

const coma = (numero, decimales) => Number(numero).toFixed(decimales).replace(".", ",");
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

function crear(etiqueta, clase, texto) {
  const nodo = document.createElement(etiqueta);
  if (clase) nodo.className = clase;
  if (texto !== undefined) nodo.textContent = texto;
  return nodo;
}

function enlaceA(direccion, texto) {
  const enlace = crear("a", "", texto);
  enlace.href = direccion;
  enlace.target = "_blank";
  enlace.rel = "noopener noreferrer";
  return enlace;
}

// ---------------------------------------------------------------- Etapas

function textoDeEtapa(e) {
  switch (e.etapa) {
    case "leyendo": return "Leyendo la pregunta";
    case "lectura": return `Pregunta leída: ${PIDE[e.tipo] || e.tipo}`;
    case "buscando": return "Buscando evidencias en los documentos";
    case "evidencias":
      return e.validas
        ? `${plural(e.validas, "evidencia supera", "evidencias superan")} el mínimo de similitud (la mejor, ${coma(e.mejor, 2)})`
          + (e.por_palabras ? "; otra más, encontrada por sus palabras" : "")
        : `Ninguna evidencia llega al mínimo de similitud (la mejor, ${coma(e.mejor, 2)}; el mínimo es ${coma(e.minimo, 2)})`
          + (e.por_palabras ? `, pero ${plural(e.por_palabras, "habla", "hablan")} de lo que preguntas con esas mismas palabras` : "");
    case "redactando": return `Redactando con ${nombreDe(e.modelo)} a partir de ${plural(e.evidencias, "evidencia", "evidencias")}`;
    case "comprobada":
      if (!e.responde) return "El modelo no ha encontrado la respuesta en las evidencias";
      return e.quitadas
        ? `Citas comprobadas: ${plural(e.quitadas, "frase quitada", "frases quitadas")} por no poder comprobarse`
        : "Citas comprobadas: no se ha quitado ninguna frase";
    case "cifras": return e.con_dato ? "Cifras leídas de las series y calculadas por el programa" : "Las series no tienen ese dato";
    default: return "";
  }
}

function anotarEtapa(lista, evento) {
  const texto = textoDeEtapa(evento);
  if (!texto) return;
  let linea = lista.querySelector(".en-curso");
  if (linea && linea.dataset.etapa === SUSTITUYE[evento.etapa]) {
    linea.textContent = texto;                    // «Buscando…» pasa a decir lo que se ha encontrado
  } else {
    if (linea) linea.classList.remove("en-curso");
    linea = lista.appendChild(crear("li", "", texto));
  }
  linea.dataset.etapa = evento.etapa;
  linea.classList.toggle("en-curso", EN_CURSO.has(evento.etapa));
}

// ---------------------------------------------------------------- Citas y ficha de una evidencia

// La evidencia número n de una respuesta, si se pasó al modelo. Un [n] que no es una evidencia
// es una serie estadística: su fuente está en la lista del final.
const evidenciaDe = (resultado, n) => (resultado.evidencias || []).find((evidencia) => evidencia.n === n && evidencia.valida);

function cerrarFicha() {
  if (ficha.hidden) return;
  ficha.hidden = true;
  document.body.classList.remove("con-ficha");
  abiertaDesde?.classList.remove("abierta");
  if (abiertaDesde?.isConnected) abiertaDesde.focus({ preventScroll: true });
  abiertaDesde = null;
}

function abrirFicha(evidencia, resultado, desde) {
  abiertaDesde?.classList.remove("abierta");
  abiertaDesde = desde;
  desde.classList.add("abierta");
  fichaRotulo.textContent = `Evidencia ${evidencia.n}`;
  fichaCuerpo.replaceChildren(
    crear("h2", "", evidencia.titulo),
    crear("p", "ficha-lugar", evidencia.lugar),
    crear("p", "ficha-datos", `${evidencia.procedencia}. Similitud con la pregunta: ${coma(evidencia.similitud, 2)}`
      + (evidencia.por_palabras ? ". Se encontró por las palabras que comparte con ella, no por esa similitud."
        : `; el mínimo para usarla es ${coma(resultado.minimo, 2)}.`)),
  );
  if (/^https?:\/\//.test(evidencia.url)) {
    fichaCuerpo.appendChild(crear("p", "ficha-enlace")).append(enlaceA(evidencia.url, "Abrir el documento original"));
  }
  if (evidencia.licencia) fichaCuerpo.append(crear("p", "ficha-aviso", `Licencia del texto: ${evidencia.licencia}.`));
  if (evidencia.reservado) {
    fichaCuerpo.append(crear("p", "ficha-aviso", "En esta muestra pública no se reproduce su texto: se puede leer en el documento original."));
    ficha.hidden = false;
    document.body.classList.add("con-ficha");
    fichaCerrar.focus({ preventScroll: true });
    return;
  }
  fichaCuerpo.append(crear("p", "ficha-aviso",
    "El modelo recibió este texto entero. Va marcado el fragmento que más "
    + (evidencia.por_palabras ? "palabras comparte con la pregunta" : "se parece a la pregunta") + ": por él se encontró."));

  // El texto, un párrafo por línea. El fragmento marcado puede empezar en un párrafo y acabar en otro.
  const texto = fichaCuerpo.appendChild(crear("div", "ficha-texto"));
  let parrafo = null;
  let marca = null;
  for (const [trozo, marcado] of [[evidencia.antes, false], [evidencia.fragmento, true], [evidencia.despues, false]]) {
    trozo.split("\n").forEach((pieza, k) => {
      if (k) parrafo = null;                       // salto de línea: lo que siga va en otro párrafo
      if (!pieza) return;
      parrafo ??= texto.appendChild(crear("p"));
      const nodo = parrafo.appendChild(marcado ? crear("mark", "", pieza) : document.createTextNode(pieza));
      if (marcado) marca ??= nodo;
    });
  }

  ficha.hidden = false;
  document.body.classList.add("con-ficha");
  // El fragmento, a la vista; si ya lo está sin desplazar, se deja el principio de la ficha.
  const cabe = !marca || marca.offsetTop + marca.offsetHeight < fichaCuerpo.clientHeight;
  fichaCuerpo.scrollTop = cabe ? 0 : marca.offsetTop - fichaCuerpo.clientHeight / 3;
  fichaCerrar.focus({ preventScroll: true });
}

function botonDeCita(n, resultado) {
  const evidencia = evidenciaDe(resultado, n);
  const cita = crear("button", "cita", `[${n}]`);
  cita.type = "button";
  cita.title = evidencia ? `Ver la evidencia ${n}: ${evidencia.titulo}` : `Ir a la fuente ${n}`;
  cita.setAttribute("aria-label", cita.title);
  cita.addEventListener("click", () => {
    if (evidencia) { abrirFicha(evidencia, resultado, cita); return; }
    const linea = cita.closest(".respuesta")?.querySelector(`.fuentes [data-n="${n}"]`);
    if (!linea) return;
    linea.scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth", block: "center" });
    linea.classList.remove("senalada");
    void linea.offsetWidth;                        // para que el destello empiece de nuevo
    linea.classList.add("senalada");
  });
  return cita;
}

// Escribe un texto en un nodo y convierte cada [n] en un botón.
function conCitas(nodo, texto, resultado) {
  let resto = 0;
  for (const hallada of texto.matchAll(/\[(\d+)\]/g)) {
    nodo.append(texto.slice(resto, hallada.index), botonDeCita(Number(hallada[1]), resultado));
    resto = hallada.index + hallada[0].length;
  }
  nodo.append(texto.slice(resto));
  return nodo;
}

// ---------------------------------------------------------------- Respuesta

function pintarTabla(nodo, tabla, resultado) {
  // El título va encima y a todo lo ancho: dentro de la tabla se quedaría tan estrecho como ella.
  nodo.append(conCitas(crear("p", "dato"), tabla.titulo, resultado));
  const marco = crear("div", "marco-tabla");       // si la tabla no cabe, se desplaza dentro de su marco
  marco.tabIndex = 0;
  marco.setAttribute("role", "region");
  marco.setAttribute("aria-label", tabla.titulo);
  const cuadro = marco.appendChild(crear("table", "cifras"));
  cuadro.setAttribute("aria-label", tabla.titulo);
  const cabeza = cuadro.createTHead().insertRow();
  for (const columna of tabla.columnas) cabeza.appendChild(crear("th", "", columna)).scope = "col";
  const cuerpo = cuadro.createTBody();
  for (const fila of tabla.filas) {
    const linea = cuerpo.insertRow();
    fila.forEach((celda, columna) => {
      if (!columna) { linea.appendChild(crear("th", "", celda)).scope = "row"; return; }
      linea.append(crear("td", /^-\d/.test(celda) ? "negativa" : "", celda));
    });
  }
  nodo.append(marco);
}

function pintarCifras(nodo, bloque, resultado) {
  const lineas = bloque.split("\n");
  if (lineas[0].startsWith("Cifras (")) nodo.append(crear("p", "rotulo", lineas.shift()));
  let titulo = "";
  let cuadro = [];
  const cerrarCuadro = () => {
    if (!cuadro.length) return;
    // El servidor envía cada tabla también por celdas; si faltara, se enseña el texto alineado.
    const tabla = (resultado.tablas || []).find((una) => una.titulo === titulo);
    if (tabla) {
      pintarTabla(nodo, tabla, resultado);
    } else {
      if (titulo) nodo.append(conCitas(crear("p", "dato"), titulo, resultado));
      nodo.append(crear("pre", "cuadro", cuadro.join("\n")));
    }
    titulo = "";
    cuadro = [];
  };
  lineas.forEach((linea, i) => {
    if (linea.startsWith("  ")) { cuadro.push(linea.slice(2)); return; }   // fila de una tabla
    cerrarCuadro();
    if (!linea.trim()) return;
    if (lineas[i + 1]?.startsWith("  ")) { titulo = linea; return; }       // título de la tabla que viene
    // «Gran Depresión, Estados Unidos:» encabeza los cálculos de una crisis.
    if (linea.endsWith(":")) { nodo.append(crear("p", "crisis", linea.slice(0, -1))); return; }
    nodo.append(conCitas(crear("p", "dato"), linea.replace(/^- /, ""), resultado));
  });
  cerrarCuadro();
}

function pintarNotas(nodo, bloque, resultado) {
  const [rotulo, ...lineas] = bloque.split("\n");
  nodo.append(crear("p", "rotulo", rotulo));
  for (const linea of lineas) if (linea.trim()) nodo.append(conCitas(crear("p", "nota"), linea, resultado));
}

function pintarFuentes(nodo, bloque, resultado) {
  const lista = crear("ol", "fuentes");
  for (let linea of bloque.split("\n").slice(1)) {
    if (!linea.trim()) continue;
    const elemento = lista.appendChild(crear("li"));
    const cabeza = linea.match(/^\[(\d+)\]\s*/);
    if (cabeza) {
      const n = Number(cabeza[1]);
      elemento.dataset.n = n;
      // El número de una evidencia abre su ficha; el de una serie estadística es solo texto.
      elemento.append(evidenciaDe(resultado, n) ? botonDeCita(n, resultado) : `[${n}]`, " ");
      linea = linea.slice(cabeza[0].length);
    }
    const hallado = linea.match(/https?:\/\/\S+/);
    if (!hallado) { elemento.append(linea); continue; }
    const enlace = enlaceA(hallado[0], hallado[0]);
    try { enlace.textContent = new URL(hallado[0]).hostname; } catch { /* se deja la dirección entera */ }
    elemento.append(linea.slice(0, hallado.index), enlace, linea.slice(hallado.index + hallado[0].length));
  }
  nodo.append(lista);
}

function pintarRespuesta(nodo, resultado) {
  let enCifras = false;    // las cifras de dos series o de dos crisis van separadas por una línea en blanco
  for (const bloque of resultado.respuesta.split(/\n{2,}/)) {
    enCifras = bloque.startsWith("Cifras (") || (enCifras && !/^(Referencias|Notas y limitaciones):/.test(bloque));
    if (enCifras) pintarCifras(nodo, bloque, resultado);
    else if (bloque.startsWith("Referencias:")) pintarFuentes(nodo, bloque, resultado);
    else if (bloque.startsWith("Notas y limitaciones:")) pintarNotas(nodo, bloque, resultado);
    else nodo.append(conCitas(crear("p", resultado.abstencion ? "abstencion" : ""), bloque, resultado));
  }
}

// Los documentos que devolvió la búsqueda, con su similitud y lo que se hizo con cada uno.
function pintarRecuperados(como, resultado) {
  if (!resultado.evidencias?.length) return;
  const porPalabras = resultado.evidencias.filter((evidencia) => evidencia.por_palabras).length;
  const anadido = porPalabras ? ` (y ${porPalabras > 1 ? "los que se añaden" : "el que se añade"} por sus palabras)` : "";
  como.append(crear("p", "recuperados-rotulo", `Documentos recuperados, del más al menos parecido a la pregunta${anadido}:`));
  const lista = como.appendChild(crear("ul", "recuperados"));
  for (const evidencia of resultado.evidencias) {
    let destino = `, por debajo del mínimo (${coma(resultado.minimo, 2)}): no se pasó al modelo`;
    if (evidencia.valida) destino = evidencia.citada ? ": citado en la respuesta" : ": pasado al modelo, que no lo cita";
    const linea = lista.appendChild(crear("li"));
    linea.append(evidencia.valida ? botonDeCita(evidencia.n, resultado) : `[${evidencia.n}]`,
      ` ${evidencia.titulo} — ${evidencia.lugar}. Similitud ${coma(evidencia.similitud, 2)}`
      + `${evidencia.por_palabras ? ", encontrado por sus palabras" : ""}${destino}.`);
  }
}

// El prompt tal como salió hacia el modelo: instrucciones, evidencias y pregunta. Plegado, porque es largo.
function pintarEnviado(como, resultado) {
  const enviado = resultado.enviado;
  if (!enviado) {
    como.append(crear("p", "motivo", "No se envió nada a ningún modelo de lenguaje."));
    return;
  }
  if (!enviado.prompt) {
    como.append(crear("p", "motivo", `Se enviaron ${enviado.tokens_prompt} tokens a ${nombreDe(resultado.modelo)}, que devolvió ${enviado.tokens_salida}. `
      + "El texto exacto solo se ve en la aplicación local, porque lleva dentro los documentos."));
    return;
  }
  const plegado = como.appendChild(crear("details", "enviado"));
  plegado.append(crear("summary", "", `Lo que se envió a ${nombreDe(resultado.modelo)}`));
  if (enviado.tokens_prompt != null && enviado.tokens_salida != null) {
    plegado.append(crear("p", "", `Ocupa ${enviado.tokens_prompt} tokens; el modelo devolvió ${enviado.tokens_salida}. ` +
      "Es el texto exacto: las instrucciones, las evidencias y la pregunta."));
  }
  const texto = plegado.appendChild(crear("pre", "cuadro enviado-texto", enviado.prompt));
  texto.tabIndex = 0;   // para poder recorrerlo con el teclado
}

function pintarComo(nodo, etapas, resultado) {
  const como = crear("details", "como");
  const quien = resultado.modelo ? ` con ${nombreDe(resultado.modelo)}` : ", sin modelo de lenguaje";
  como.append(crear("summary", "", `Cómo se ha respondido, en ${coma(resultado.segundos, 1)} s${quien}`), etapas);
  if (resultado.motivo) como.append(crear("p", "motivo", resultado.motivo));
  pintarRecuperados(como, resultado);
  pintarEnviado(como, resultado);
  nodo.append(como);
}

// ---------------------------------------------------------------- Preguntar

async function* lineasDe(respuesta) {
  // El servidor envía un objeto JSON por línea, a medida que avanza.
  const lector = respuesta.body.getReader();
  const descodificador = new TextDecoder();
  let resto = "";
  for (;;) {
    const { value, done } = await lector.read();
    resto += descodificador.decode(value || new Uint8Array(), { stream: !done });
    const lineas = resto.split("\n");
    resto = lineas.pop();
    for (const linea of lineas) if (linea.trim()) yield JSON.parse(linea);
    if (done) break;
  }
  if (resto.trim()) yield JSON.parse(resto);
}

function ocupar(si) {
  ocupado = si;
  boton.disabled = si;
}

// Los avisos de una pregunta: del servidor, según llegan, o de la muestra, ya guardados.
async function* avisosDe(texto) {
  if (guardadas) { yield* guardadas[texto]; return; }
  const recibido = await fetch("api/preguntar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pregunta: texto, modelo: selector.value || undefined }),
  });
  if (!recibido.ok) {
    const cuerpo = await recibido.json().catch(() => ({}));
    throw new Error(cuerpo.error || `El servidor ha respondido con el código ${recibido.status}.`);
  }
  yield* lineasDe(recibido);
}

async function preguntar(texto) {
  if (ocupado) return;
  ocupar(true);
  cerrarFicha();
  document.body.classList.remove("vacio");

  const turno = crear("li", "turno");
  const respuesta = crear("div", "respuesta");
  const etapas = crear("ul", "etapas");
  respuesta.append(etapas);
  turno.append(crear("p", "pregunta", texto), respuesta);
  hilo.append(turno);
  turno.scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth", block: "start" });
  anotarEtapa(etapas, { etapa: "leyendo" });

  let final = null;
  try {
    for await (const evento of avisosDe(texto)) {
      if (evento.etapa === "respuesta" || evento.etapa === "error") final = evento;
      else anotarEtapa(etapas, evento);
    }
    if (!final) throw new Error("El servidor ha cortado la respuesta antes de terminar. Vuelve a preguntar.");
  } catch (error) {
    // fetch lanza TypeError cuando no llega al servidor
    final = { etapa: "error", mensaje: error instanceof TypeError ? SIN_SERVIDOR : error.message };
  }

  etapas.querySelector(".en-curso")?.classList.remove("en-curso");
  if (final.etapa === "error") {
    etapas.remove();
    respuesta.append(crear("p", "error", final.mensaje));
  } else {
    pintarRespuesta(respuesta, final);
    pintarComo(respuesta, etapas, final);       // las etapas pasan a estar plegadas bajo la respuesta
    if (final.sin_registrar) respuesta.append(crear("p", "error", final.sin_registrar));
    else exportar.hidden = Boolean(guardadas);  // ya hay al menos una respuesta en el registro
  }
  ocupar(false);
  campo.focus();
}

// ---------------------------------------------------------------- Caja, ejemplos y ficha

function ajustarAltura() {
  campo.style.height = "auto";
  campo.style.height = `${campo.scrollHeight}px`;
}

caja.addEventListener("submit", (evento) => {
  evento.preventDefault();
  const texto = campo.value.trim();
  if (!texto || ocupado) return;
  if (!guardadas) campo.value = "";
  ajustarAltura();
  preguntar(texto);
});

campo.addEventListener("input", ajustarAltura);
campo.addEventListener("keydown", (evento) => {
  // Intro envía; Mayúsculas + Intro cambia de línea.
  if (evento.key === "Enter" && !evento.shiftKey && !evento.isComposing) {
    evento.preventDefault();
    caja.requestSubmit();
  }
});

for (const ejemplo of document.querySelectorAll("#ejemplos button")) {
  ejemplo.addEventListener("click", () => preguntar(ejemplo.textContent));
}

fichaCerrar.addEventListener("click", cerrarFicha);
document.addEventListener("keydown", (evento) => {
  if (evento.key === "Escape") cerrarFicha();
});

// ---------------------------------------------------------------- Modelo que redacta y estado del servidor

// La elección se recuerda en este navegador. Si no deja guardar (modo privado), no se recuerda y ya está.
function recordado() { try { return localStorage.getItem("modelo"); } catch { return null; } }
function recordar(modelo) { try { localStorage.setItem("modelo", modelo); } catch { /* sin recuerdo */ } }

function pintarModelos(actual) {
  selector.replaceChildren();
  for (const modelo of actual.modelos) {
    nombres[modelo.id] = modelo.nombre;
    const opcion = crear("option", "", `${modelo.opcion}${modelo.motivo ? " (no disponible)" : ""}`);
    opcion.value = modelo.id;
    opcion.disabled = Boolean(modelo.motivo);
    selector.append(opcion);
  }
  const disponibles = actual.modelos.filter((modelo) => !modelo.motivo).map((modelo) => modelo.id);
  selector.value = disponibles.includes(recordado()) ? recordado() : (actual.modelo || "");
  selector.hidden = !actual.modelos.length;
}

selector.addEventListener("change", () => recordar(selector.value));

// Sin servidor detrás: la caja pasa a ser un desplegable con las preguntas guardadas.
async function abrirMuestra() {
  const muestra = await (await fetch("muestra.json")).json();
  guardadas = muestra.respuestas;
  nombres[muestra.modelo.id] = muestra.modelo.nombre;
  const lista = crear("select", "guardadas");
  lista.setAttribute("aria-label", "Pregunta guardada");
  for (const pregunta of Object.keys(guardadas)) lista.append(crear("option", "", pregunta));
  lista.addEventListener("change", () => { campo.value = lista.value; });
  campo.value = lista.value;
  campo.hidden = true;
  campo.after(lista);
  document.getElementById("bienvenida").append(crear("p", "",
    "Esto es una muestra: enseña respuestas que el sistema ya dio. Para preguntar cualquier otra cosa hay que ejecutarlo en un ordenador."));
  estado.textContent = "Muestra con respuestas guardadas";
}

async function mirarEstado() {
  try {
    const recibido = await fetch("api/estado");
    if (recibido.status === 404) { await abrirMuestra(); return; }
    const actual = await recibido.json();
    pintarModelos(actual);
    exportar.hidden = !actual.registradas;
    const caidos = actual.modelos.filter((modelo) => modelo.motivo).map((modelo) => `No está disponible ${modelo.nombre}: ${modelo.motivo}`);
    estado.textContent = actual.listo ? caidos.join(". ") : "Preparando los datos";
    if (!actual.listo) setTimeout(mirarEstado, 1500);
  } catch {
    estado.textContent = "Sin conexión con el servidor local";
  }
}

mirarEstado();
campo.focus();
