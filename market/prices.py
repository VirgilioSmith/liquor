"""Public competitor prices -> data/market.json. Standard library only, no keys, no paid services.
Low volume on purpose: one request per second, only public catalogue pages allowed by robots.txt."""
import html, json, re, sys, time, unicodedata, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'market.json'
UA = 'Mozilla/5.0 (compatible; price-check)'


def get(url):
    time.sleep(1)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=40) as res:
        return res.read().decode('utf-8', 'replace')


QUERIES = []  # only what is worth asking: already matched there, then our best sellers
BUDGET = 600  # seconds; a shop that slows us down must not cost the others their update
AGENT = 'price-check-agent (AI agent; automated)'
PROFILE = 'https://shopify.dev/ucp/agent-profiles/2026-04-08/valid-with-capabilities.json'


def ucp_search(host, query):
    """The catalogue search Shopify stores publish for automated assistants (see /agents.md on each one)."""
    body = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'search_catalog', 'arguments': {
        'meta': {'ucp-agent': {'profile': PROFILE}},
        'catalog': {'query': query, 'context': {'address_country': 'DO', 'currency': 'DOP'}, 'pagination': {'limit': 10}}}}}
    req = urllib.request.Request('https://%s/api/ucp/mcp' % host, json.dumps(body).encode(), {
        'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'User-Agent': AGENT})
    for attempt in range(4):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(req, timeout=40) as res:
                reply = json.load(res)
            return json.loads(reply['result']['content'][0]['text']).get('products', [])
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            wait = error.headers.get('Retry-After', '')
            time.sleep(min(int(wait) if wait.isdigit() else 20 * (attempt + 1), 60))


def shopify_shop(host):
    rows, failures, stop = {}, 0, time.monotonic() + BUDGET
    for query in QUERIES:
        if time.monotonic() > stop:
            raise RuntimeError('la tienda va muy lenta; se conservan sus precios anteriores')
        try:
            products = ucp_search(host, query)
        except (OSError, KeyError, ValueError) as error:
            failures += 1
            if failures > 5:
                raise RuntimeError('demasiadas consultas fallidas: %s' % error)
            continue
        for product in products:
            for v in product.get('variants', []):
                price = v.get('price', {})
                unit = re.match(r'(1 unidad|default title|unidad)', v.get('title', '').strip().lower())
                if price.get('currency') != 'DOP' or not price.get('amount') or not v.get('availability', {}).get('available', True):
                    continue
                if not unit and len(product['variants']) > 1:
                    continue
                name = product['title']
                rows[(product['url'], v.get('id'))] = {'name': name, 'price': price['amount'] / 100, 'barcode': v.get('sku') or '', 'url': product['url']}
    return list(rows.values())


def casa_cana():
    return shopify_shop('www.lacasadelacanard.com')


def bottle_shop():
    """The shop page embeds its catalogue, including barcode (sku)."""
    page = get('https://btlshop.com.do/tienda')
    flight = ''.join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', page, re.S))
    start = flight.index('"initialProducts":') + len('"initialProducts":')
    products, _ = json.JSONDecoder().raw_decode(flight[start:])
    return [{'name': re.sub(r'\s+Unds$', '', p['name']), 'price': float(p['price']), 'barcode': p.get('sku') or '',
             'url': 'https://btlshop.com.do' + p['permalink']} for p in products if p.get('price')]


def licores_fernandez():
    urls = re.findall(r'<loc>([^<]*/productos/[^<]+)</loc>', get('https://www.licoresfernandez.com/sitemap.xml'))
    rows = []
    for url in urls:
        url = url.replace('.com//', '.com/')
        try:
            page = get(url)
        except OSError:
            continue
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
            try:
                item = json.loads(block)
            except ValueError:
                continue
            if item.get('@type') == 'Product' and item.get('offers', {}).get('price'):
                rows.append({'name': item['name'], 'price': float(item['offers']['price']), 'barcode': item.get('sku') or '', 'url': url})
    return rows


def vocatus():
    rows, seen = [], set()
    for page_number in range(1, 80):
        page = get('https://vocatus.com.do/shop' + ('' if page_number == 1 else '/page/%d' % page_number))
        new = 0
        for card in page.split('oe_product_image_link')[1:]:
            link = re.search(r'href="(/shop/[^"?#]+)', card)
            name = re.search(r'o_wsale_products_item_title.*?<a[^>]*content="([^"]*)"', card, re.S)
            price = re.search(r'price_reduce[^>]*>[^<]*<span class="oe_currency_value">([\d,.]+)', card)
            if link and name and price and link.group(1) not in seen:
                seen.add(link.group(1))
                new += 1
                rows.append({'name': html.unescape(name.group(1)), 'price': float(price.group(1).replace(',', '')), 'barcode': '', 'url': 'https://vocatus.com.do' + link.group(1)})
        if not new:
            break
    return rows


STORES = [('fernandez', 'Licores Fernández', 'Santo Domingo', licores_fernandez),
          ('bottleshop', 'Bottle Shop', 'La Romana', bottle_shop),
          ('vocatus', 'Vocatus', 'Cibao', vocatus),
          ('cana', 'La Casa de la Caña', 'Santo Domingo', casa_cana)]
NOISE = {'ron', 'whisky', 'whiskey', 'vodka', 'tequila', 'cerveza', 'vino', 'licor', 'de', 'del', 'la', 'el', 'botella', 'unds', 'und', 'original'}
SYNONYMS = {'aos': 'anos', 'pequea': 'pequena', 'peq': 'pequena', 'med': 'mediana', 'gde': 'grande', 'ano': 'anos'}


def parts(name):
    """(size in ml or None, significant words). Packs and boxes get a marker so they never match a single unit."""
    text = unicodedata.normalize('NFKD', name.lower()).encode('ascii', 'ignore').decode()
    size = None
    m = re.search(r'(\d+(?:\.\d+)?)\s*(ml|cl|lt|l|oz)\b', text)
    if m:
        size = round(float(m.group(1)) * {'ml': 1, 'cl': 10, 'lt': 1000, 'l': 1000, 'oz': 29.57}[m.group(2)])
        text = text[:m.start()] + ' ' + text[m.end():]
    elif re.search(r'\blitro\b', text):
        size, text = 1000, re.sub(r'\blitro\b', ' ', text)
    words = {SYNONYMS.get(w, w) for w in re.findall(r'[a-z0-9]+', text)}
    return size, frozenset(words - NOISE)


def same_size(a, b):
    return a is not None and b is not None and abs(a - b) <= max(a, b) * .03


def match(product, rows, size, words):
    code = product['code'].lstrip('0')
    if len(code) >= 8 and code.isdigit():
        for row in rows:
            # Same barcode but a clearly different size on the label: not trustworthy
            if row['barcode'].lstrip('0') == code and (size is None or row['size'] is None or same_size(size, row['size'])):
                return row, 'barcode'
    found = [r for r in rows if same_size(size, r['size']) and r['words'] == words]
    return (min(found, key=lambda r: r['price']), 'name') if words and found else (None, None)


def main():
    data = json.loads((ROOT / 'data' / 'analytics.json').read_text(encoding='utf-8'))
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    today = datetime.now(timezone(timedelta(hours=-4))).date().isoformat()
    since = (date.fromisoformat(data['cutoff'][:10]) - timedelta(days=89)).isoformat()
    sales = {}
    for x in data['detail']:
        if x['date'] >= since:
            sales[x['code']] = sales.get(x['code'], 0) + x['income']
    known = {i['code'] for i in old.get('items', []) if any(o['store'] == 'cana' for o in i['offers'])}
    candidates = sorted((p for p in data['inventory'] if p['active'] and p['price']),
                        key=lambda p: (p['code'] not in known, -sales.get(p['code'], 0)))
    for p in candidates[:max(len(known), 60)]:
        text = re.sub(r'\d+(\.\d+)?\s*(ml|cl|lt|l|oz)\b', ' ', p['name'], flags=re.I)
        QUERIES.append(' '.join(text.split()))
    stores, catalogues = [], {}
    for key, label, city, fetch in STORES:
        try:
            rows = fetch()
            if not rows:
                raise ValueError('catálogo vacío')
        except Exception as error:  # one broken store must not erase the others
            print(label, 'FALLÓ:', error, file=sys.stderr)
            rows = None
        if rows is not None:
            for r in rows:
                r['size'], r['words'] = parts(r['name'])
            catalogues[key] = rows
        previous = next((s for s in old.get('stores', []) if s['id'] == key), {})
        stores.append({'id': key, 'name': label, 'city': city,
                       'products': len(rows) if rows is not None else previous.get('products', 0),
                       'updated': today if rows is not None else previous.get('updated')})
        print(label, 'sin datos' if rows is None else len(rows), flush=True)
    if not catalogues:
        sys.exit('Ninguna tienda respondió')
    before = {i['code']: i for i in old.get('items', [])}
    items = []
    for p in data['inventory']:
        if not p['active'] or not p['price']:
            continue
        size, words = parts(p['name'])
        offers = [o for o in before.get(p['code'], {}).get('offers', []) if o['store'] not in catalogues]
        for key, rows in catalogues.items():
            row, how = match(p, rows, size, words)
            # A price under half or over double is almost always another presentation
            if row and .5 <= row['price'] / p['price'] <= 2:
                offers.append({'store': key, 'price': row['price'], 'name': row['name'], 'url': row['url'], 'match': how})
        if offers:
            items.append({'code': p['code'], 'name': p['name'], 'category': p['category'], 'mine': p['price'], 'cost': p.get('cost') or None,
                          'sales90': round(sales.get(p['code'], 0), 2), 'offers': offers})
    items.sort(key=lambda i: -i['sales90'])
    OUT.write_text(json.dumps({'updated': today, 'stores': stores, 'items': items}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print('productos con al menos un precio:', len(items))


if __name__ == '__main__':
    main()
