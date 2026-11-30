"""Product copy and short links for the local shop demo."""
from html import escape

from wardrobe import STYLES

DETAILS = {
    "glasses": [
        (49, "Gafas sin montura con lentes degradadas de azul humo a ámbar y patillas en tono champán."),
        (55, "Lentes rasgadas de color rosa con varillas metálicas cálidas."),
        (45, "Gafas deportivas estrechas con lentes azules y patillas envolventes."),
        (35, "Montura oscura redondeada con pequeños detalles metálicos."),
    ],
    "hat": [
        (24, "Gorra azul de visera curvada con paneles en contraste."),
        (39, "Tiara abierta de tono dorado con gemas rosas facetadas."),
        (32, "Diadema dorada con un colgante verde en forma de gota."),
        (36, "Abanico de plumas verde azulado sobre una banda dorada con una piedra verde."),
        (34, "Tres plumas rosas inclinadas hacia un lado sobre una banda con gemas."),
        (29, "Gorra negra de visera curva con costuras entre paneles y el texto REAL en blanco."),
        (25, "Gorro verde grisáceo de punto acanalado con vuelta."),
        (35, "Gorra marinera azul marino con copa ancha, visera corta y botones laterales dorados."),
    ],
    "jewelry": [
        (18, "Par de aros dorados pulidos con cierre a juego."),
        (22, "Par de gotas rosas facetadas suspendidas de cierres dorados."),
    ],
}
CATEGORIES = {"glasses": "Gafas", "hat": "Sombreros y tocados", "jewelry": "Joyería"}
NAMES = {
    "glasses": ("Gafas originales 3D", "Gafas ojo de gato rosa 3D", "Gafas deportivas azules 3D", "Montura clásica"),
    "hat": ("Gorra azul", "Tiara de gemas", "Diadema esmeralda", "Abanico de plumas verde azulado",
            "Tocado rosa lateral", "Gorra negra REAL 3D", "Gorro de punto 3D", "Gorra marinera 3D"),
    "jewelry": ("Aros dorados", "Pendientes de gota rosa"),
}

DOWNLOADS = {
    "h6": "black-baseball-cap.glb",
    "h7": "ribbed-beanie.glb",
    "h8": "navy-deck-cap.glb",
}
PRODUCTS = {}
for category, styles in STYLES.items():
    for index, _ in enumerate(styles):
        price, description = DETAILS[category][index]
        code = f"{category[0]}{index + 1}"
        PRODUCTS[code] = {
            "id": code, "name": NAMES[category][index], "category": category, "index": index,
            "price": f"{price} €", "description": description,
            "image": f"/product-images/{code}.jpg", "buy": f"/b/{code}",
        }


def buy_page(product, complete):
    """Render an item page without any payment or order processing."""
    item = {key: escape(str(value), quote=True) for key, value in product.items()}
    message = "<p class='demo-confirmation' role='status'>Compra simulada completada.</p>" if complete else ""
    model = DOWNLOADS.get(product["id"])
    download = f'<a class="action" href="/models/{model}" download>Descargar modelo 3D</a>' if model else ""
    purchase = (f'<a class="action primary" data-dialog="purchase" href="{item["buy"]}?demo=1">Simular compra</a>'
                if not complete else "")
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{item['name']} · Tienda de demostración</title>
  <link rel="stylesheet" href="/ui.css">
  <script defer src="/dialogs.js"></script>
</head>
<body>
  <main class="studio">
    <header><a class="back-link" href="/">Volver al catálogo</a><span class="local">Tienda local de demostración</span></header>
    <article class="product-detail">
      <img src="{item['image']}" alt="Vista de {item['name']}" width="640" height="420">
      <div class="product-copy">
        <p class="product-category">{CATEGORIES[product['category']]}</p>
        <h1>{item['name']}</h1>
        <p>{item['description']}</p>
        <p class="price">{item['price']} <small>Precio de ejemplo</small></p>
        <div class="product-actions">
          <a class="action" href="/?test={item['id']}#try-on">Probar</a>
          {purchase}
          {download}
        </div>
        {message}
        <p>La simulación funciona sin datos de pago ni de envío.</p>
        <p>Enlace corto <a class="back-link" href="{item['buy']}">{item['buy']}</a></p>
      </div>
    </article>
    <dialog id="purchase" aria-labelledby="purchase-title">
      <h2 id="purchase-title">Confirmar compra simulada</h2>
      <p>{item['name']} · {item['price']} de ejemplo.</p>
      <div class="product-actions">
        <form method="dialog"><button autofocus>Cancelar</button></form>
        <a class="action primary" href="{item['buy']}?demo=1">Confirmar simulación</a>
      </div>
    </dialog>
  </main>
</body>
</html>"""
