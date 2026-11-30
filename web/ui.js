const camera = document.querySelector("#camera");
const preview = document.querySelector("#result");
const placeholder = document.querySelector("#placeholder");
const toggle = document.querySelector("#toggle");
const mirror = document.querySelector("#mirror");
const status = document.querySelector("#status");
const choices = document.querySelector("#choices");
const catalogView = document.querySelector("#catalog");
const cardTemplate = document.querySelector("#product-card");
const tryOn = document.querySelector("#try-on");
const metricsList = document.querySelector("#metrics");
const measureEmpty = document.querySelector("#measure-empty");
const labels = { glasses: "Gafas", hat: "Sombreros y tocados", jewelry: "Joyería" };
const measurementLabels = {
  PD: "Distancia pupilar", Bridge: "Puente nasal", "Face width": "Ancho de rostro",
  "Face height": "Alto de rostro", "Jaw width": "Ancho de mandíbula",
  yaw: "Giro horizontal", pitch: "Inclinación vertical", roll: "Inclinación lateral",
};
const search = document.querySelector("#search");
const categoryFilter = document.querySelector("#category");
const catalogStatus = document.querySelector("#catalog-status");
const catalogError = document.querySelector("#catalog-error");
const cameraError = document.querySelector("#camera-error");
const selectionStatus = document.querySelector("#selection-status");
const clear = document.querySelector("#clear");
const undo = document.querySelector("#undo");
const retry = document.querySelector("#retry-catalog");
const selected = { glasses: -1, hat: -1, jewelry: -1 };
const canvas = document.createElement("canvas");
const context = canvas.getContext("2d", { alpha: false });
let products = [];
let productCards = [];
let previousSelection;
let stream;
let capture;
let previewURL;
let lastMetrics = "";

function updateChoices(message = "") {
  for (const select of choices.querySelectorAll("select")) {
    select.value = selected[select.name];
  }
  clear.disabled = Object.values(selected).every(value => value === -1);
  selectionStatus.textContent = message;
}

function selectProduct(category, index, name) {
  selected[category] = index;
  previousSelection = undefined;
  undo.hidden = true;
  updateChoices(index === -1 ? `${labels[category]}: sin accesorio.` : `Seleccionado: ${name}.`);
}

function openTryOn() {
  tryOn.hidden = false;
  tryOn.scrollIntoView({ block: "start" });
  const target = toggle.disabled ? tryOn : toggle;
  target.focus({ preventScroll: true });
}

function testProduct(product) {
  selectProduct(product.category, product.index, product.name);
  openTryOn();
}

function productCard(product) {
  const card = cardTemplate.content.firstElementChild.cloneNode(true);
  const image = card.querySelector("img");
  image.src = product.image;
  image.alt = `Vista de ${product.name}`;
  card.querySelector("h4").textContent = product.name;
  card.querySelector(".catalog-price").textContent = `${product.price} · precio de ejemplo`;
  const test = card.querySelector("button");
  test.setAttribute("aria-label", `Probar ${product.name}`);
  test.addEventListener("click", () => testProduct(product));
  const buy = card.querySelector("a");
  buy.href = product.buy;
  buy.setAttribute("aria-label", `Comprar ${product.name}`);
  return card;
}

function searchable(text) {
  return text.toLocaleLowerCase("es").normalize("NFD").replace(/\p{Diacritic}/gu, "");
}

function filterCatalog() {
  const term = searchable(search.value.trim());
  const category = categoryFilter.value;
  let count = 0;
  for (const { product, card } of productCards) {
    const matchesCategory = !category || product.category === category;
    card.hidden = !matchesCategory || !searchable(`${product.name} ${product.description}`).includes(term);
    if (!card.hidden) count++;
  }
  for (const section of catalogView.children) {
    section.hidden = !section.querySelector(".product-card:not([hidden])");
  }
  catalogStatus.textContent = count
    ? `${count} ${count === 1 ? "accesorio" : "accesorios"}`
    : "No hay resultados. Cambia la búsqueda o limpia los filtros.";
}

async function loadStyles() {
  retry.hidden = true;
  catalogError.textContent = "";
  catalogStatus.textContent = "Cargando productos…";
  try {
    const response = await fetch("/api/products");
    if (!response.ok) throw new Error();
    products = await response.json();
  } catch {
    catalogStatus.textContent = "";
    catalogError.textContent = "No se pudo cargar el catálogo. Comprueba el servidor local y pulsa Reintentar carga.";
    retry.hidden = false;
    return;
  }
  catalogView.replaceChildren();
  choices.replaceChildren();
  productCards = [];
  for (const [category, title] of Object.entries(labels)) {
    const entries = products.filter(product => product.category === category);
    const section = document.createElement("section");
    section.className = "catalog-group";
    const heading = document.createElement("h3");
    heading.textContent = title;
    const grid = document.createElement("div");
    grid.className = "product-grid";
    for (const product of entries) {
      const card = productCard(product);
      grid.append(card);
      productCards.push({product, card});
    }
    section.append(heading, grid);
    catalogView.append(section);

    const label = document.createElement("label");
    label.textContent = title;
    const select = document.createElement("select");
    select.name = category;
    select.add(new Option("Sin accesorio", "-1"));
    for (const product of entries) select.add(new Option(product.name, product.index));
    select.addEventListener("change", () => {
      selectProduct(category, Number(select.value), select.selectedOptions[0].textContent);
    });
    label.append(select);
    choices.append(label);
  }
  updateChoices();
  filterCatalog();
  const requested = new URLSearchParams(location.search).get("test");
  const item = products.find(product => product.id === requested);
  if (item) testProduct(item);
}

search.addEventListener("input", () => { if (products.length) filterCatalog(); });
categoryFilter.addEventListener("change", () => { if (products.length) filterCatalog(); });
document.querySelector("#reset-filters").addEventListener("click", () => {
  search.value = "";
  categoryFilter.value = "";
  if (products.length) filterCatalog();
  search.focus();
});
document.querySelector("#open-try").addEventListener("click", openTryOn);
retry.addEventListener("click", loadStyles);
clear.addEventListener("click", () => {
  previousSelection = { ...selected };
  for (const category of Object.keys(selected)) selected[category] = -1;
  undo.hidden = false;
  updateChoices("Accesorios retirados. Puedes deshacer el cambio.");
  undo.focus();
});
undo.addEventListener("click", () => {
  Object.assign(selected, previousSelection);
  previousSelection = undefined;
  undo.hidden = true;
  updateChoices("Selección recuperada.");
  clear.focus();
});
updateChoices();

function updateMetrics(metrics) {
  const next = JSON.stringify(metrics);
  if (next === lastMetrics) return;
  lastMetrics = next;
  metricsList.hidden = !metrics.pixels;
  measureEmpty.hidden = Boolean(metrics.pixels);
  const entries = Object.entries(metrics.pixels || {}).map(([name, value]) => {
    const mm = metrics.mm?.[name];
    return [measurementLabels[name] || name, mm === undefined ? `${value} px` : `${value} px · ≈${mm} mm`];
  });
  for (const [axis, value] of Object.entries(metrics.pose || {})) {
    entries.push([measurementLabels[axis] || axis, `${value}°`]);
  }
  metricsList.replaceChildren(...entries.map(([name, value]) => {
    const item = document.createElement("div");
    const term = document.createElement("dt");
    const description = document.createElement("dd");
    term.textContent = name;
    description.textContent = value;
    item.append(term, description);
    return item;
  }));
}

function setMirror() {
  preview.classList.toggle("mirrored", mirror.checked);
}
mirror.addEventListener("change", setMirror);
setMirror();

function stopCamera(message = "") {
  capture?.abort();
  capture = undefined;
  stream?.getTracks().forEach(track => track.stop());
  stream = undefined;
  camera.srcObject = null;
  if (previewURL) URL.revokeObjectURL(previewURL);
  previewURL = undefined;
  preview.removeAttribute("src");
  preview.hidden = true;
  placeholder.hidden = false;
  toggle.textContent = "Activar cámara";
  status.textContent = "Cámara desactivada";
  cameraError.textContent = message;
  updateMetrics({});
}

async function processFrame(session, controller) {
  if (controller.signal.aborted) return;
  try {
    if (camera.videoWidth && camera.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA) {
      const scale = Math.min(1, 640 / Math.max(camera.videoWidth, camera.videoHeight));
      const width = Math.max(1, Math.round(camera.videoWidth * scale));
      const height = Math.max(1, Math.round(camera.videoHeight * scale));
      if (canvas.width !== width || canvas.height !== height) {
        canvas.width = width;
        canvas.height = height;
      }
      context.drawImage(camera, 0, 0, width, height);
      const frame = await new Promise(resolve => canvas.toBlob(resolve, "image/jpeg", 0.82));
      if (!frame) throw new Error("No se pudo leer la imagen. Vuelve a activar la cámara.");
      const response = await fetch(`/api/frame?${new URLSearchParams(selected)}`, {
        method: "POST",
        headers: { "Content-Type": "image/jpeg", "X-Try-On-Session": session },
        body: frame,
        signal: controller.signal,
      });
      if (!response.ok) throw new Error("No se pudo procesar la imagen. Comprueba el servidor local y activa la cámara de nuevo.");
      const metrics = JSON.parse(response.headers.get("X-Try-On-Metrics") || "{}");
      const rendered = await response.blob();
      if (controller.signal.aborted) return;
      const oldURL = previewURL;
      previewURL = URL.createObjectURL(rendered);
      preview.src = previewURL;
      if (oldURL) URL.revokeObjectURL(oldURL);
      preview.hidden = false;
      placeholder.hidden = true;
      const message = metrics.tracking ? "Rostro detectado" : "Buscando un rostro. Colócate en el centro.";
      if (status.textContent !== message) status.textContent = message;
      updateMetrics(metrics);
    }
    requestAnimationFrame(() => processFrame(session, controller));
  } catch (error) {
    if (!controller.signal.aborted) stopCamera("Vista interrumpida. Comprueba el servidor y vuelve a activar la cámara.");
  }
}

toggle.addEventListener("click", async () => {
  if (stream) {
    stopCamera();
    return;
  }
  toggle.disabled = true;
  cameraError.textContent = "";
  status.textContent = "Esperando permiso de cámara…";
  try {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("Abre la dirección local en un navegador compatible con la cámara.");
    }
    stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { width: { ideal: 640 }, height: { ideal: 480 } },
    });
    stream.getVideoTracks()[0].addEventListener("ended", () => stopCamera("La cámara se desconectó. Conéctala y vuelve a activarla."));
    camera.srcObject = stream;
    await camera.play();
    toggle.textContent = "Detener cámara";
    status.textContent = "Iniciando detección…";
    capture = new AbortController();
    const controller = capture;
    const session = crypto.randomUUID();
    requestAnimationFrame(() => processFrame(session, controller));
  } catch (error) {
    const message = error.name === "NotAllowedError" ? "Permiso de cámara denegado. Permite el acceso en el navegador y vuelve a activarla."
      : error.name === "NotFoundError" ? "No se encontró una cámara. Conéctala y vuelve a intentarlo."
      : error.name === "NotReadableError" ? "No se pudo abrir la cámara. Cierra otras aplicaciones que la estén usando y vuelve a intentarlo."
      : error.message;
    stopCamera(message);
  } finally {
    toggle.disabled = false;
  }
});

window.addEventListener("pagehide", () => stopCamera());
loadStyles();
