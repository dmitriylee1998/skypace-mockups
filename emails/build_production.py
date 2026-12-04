#!/usr/bin/env python3
"""Production (AWS SES) email templates in two versions, switched with New / Old in the gallery.

Old: emails/production/<Name>.html — the templates as they are today: HtmlPart with ${email_header} and
${email_footer} filled in from emails/production/source/email-header / email-footer (stored JSON-escaped, \\").
New: emails/production/new/<Name>.html — the same content (every text, link and block in the same order) in the
shared Skypace email design from build.py: page background, centered logo, white card, Roboto and the Ant Design
tokens, filled cards for the shipping preview and contacts, an alert panel for warnings, navy buttons. Only styles
change; nothing is added or removed (checked below: the text of every email is compared old vs new).

    python3 emails/build_production.py && python3 emails/build.py
"""
import json
import os
import re
import sys
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

root = Path(__file__).parent
src = root / 'production' / 'source'
out = root / 'production'
(out / 'new').mkdir(exist_ok=True)
sys.path.insert(0, str(root))
import build as B  # noqa: E402  (shared design: tokens, shell, components)

B.ASSET_URL = '../../img'  # new versions live two folders below emails/
T, txt, STRONG = B.T, B.txt, B.STRONG


def part(name):
    return (src / name).read_text().strip().replace('\\"', '"')


HEADER, FOOTER = part('email-header'), part('email-footer')
if not os.environ.get('MERGE_TAGS'):  # the CDN logo reads as an outline on the dark header: our white one in the prototype
    HEADER = HEADER.replace('https://cdn.app.skypace.com/img/logo.png', '../img/logo-white.png')
TAGLINE = re.search(r'<p>(.*?)</p>', HEADER.split('<!-- Header -->')[1]).group(1)


def group(name):
    if re.search(r'Rate', name): return 'Production: Rates'
    if re.search(r'Invite|Welcome|Registration|Organizatio|Reject|AlreadyExists|AdditionalInfo', name): return 'Production: Account'
    if re.search(r'Container', name): return 'Production: Containers'
    return 'Production: Shipments'


def body_of(raw):
    """Content between the shared header and footer; templates without them give their own body."""
    if '${email_header}' in raw:
        return raw.split('${email_header}', 1)[1].split('${email_footer}', 1)[0], ''
    m = re.search(r'<body[^>]*>(.*)</body>', raw, re.S)
    if not m:
        return raw, ''
    st = re.search(r'<style>(.*?)</style>', raw, re.S)
    return m.group(1), (re.sub(r'(^|\})\s*body\s*\{[^}]*\}', r'\1', st.group(1)) if st else '')


def old_html(raw):
    raw = raw.replace('/n', '\n')
    if '${email_header}' in raw:
        return raw.replace('${email_header}', HEADER).replace('${email_footer}', FOOTER)
    body, style = body_of(raw)
    head = HEADER.replace('</style>', style + '</style>', 1) if style else HEADER
    return f'{head} <div class="content">{body}</div> {FOOTER}'


# ---------- restyle: same tags and text, new inline styles ----------
CAPTION = txt(12, 18, T['colorTextTertiary'], STRONG, 'text-transform:uppercase;letter-spacing:0;')
PANEL = f'background:{T["colorFillQuaternary"]};border:1px solid {T["colorBorderSecondary"]};border-radius:{T["borderRadiusLG"]}px;padding:20px 24px;margin:4px 0 28px 0;'
WARN = f'background:{T["colorErrorBg"]};border:1px solid {T["colorErrorBorder"]};border-radius:{T["borderRadius"]}px;padding:20px 24px;margin:4px 0 28px 0;'
BUTTON = (f'display:inline-block;background:{T["colorBgSolid"]};color:#ffffff;border-radius:{T["borderRadius"]}px;padding:10px 28px;'
          f'font-family:{B.FONT};font-size:16px;line-height:24px;font-weight:400;text-decoration:none;margin:4px 0 16px 0;')
KEEP_TD = ('width', 'text-align', 'vertical-align', 'padding-left')
VOID = {'br', 'hr', 'img', 'meta', 'input'}


def keep(style, names):
    decl = [d.strip() for d in (style or '').split(';') if ':' in d]
    return ''.join(f'{d};' for d in decl if d.split(':')[0].strip().lower() in names)


class Restyle(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.ctx, self.label_next = [], [], False

    def zone(self):
        return next((c for c in reversed(self.ctx) if c in ('sp', 'warn', 'contacts')), None)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs); cls = (a.get('class') or '').split(); st = a.get('style') or ''; z = self.zone(); s = None
        if tag == 'div':
            kind = 'sp' if 'shipping-preview' in cls else 'warn' if 'warning-message' in cls else 'contacts' if 'contacts' in cls else None
            if kind:
                s = WARN if kind == 'warn' else PANEL
            elif z in ('sp', 'warn') and self.ctx and self.ctx[-1] == z and not cls:
                s = CAPTION + 'margin:0 0 12px 0;'  # the panel's label ("Shipping Preview", "Important")
                kind = 'label'
            elif 'title' in cls:
                s = txt(24, 32, T['colorTextHeading'], STRONG, 'text-align:center;margin:0 0 12px 0;')
            elif 'description' in cls:
                s = txt(16, 24, T['colorTextBody'], 400, 'text-align:center;margin:0 0 24px 0;')
            elif 'image' in cls:
                s = 'text-align:center;margin:0 0 24px 0;'
            else:
                s = 'margin:0;'
            self.ctx.append(kind or 'div')
        elif tag == 'h1':
            s = txt(24, 32, T['colorTextHeading'], STRONG, 'margin:0 0 16px 0;')
        elif tag == 'h2':
            s = txt(16, 24, T['colorTextHeading'], STRONG, 'margin:0 0 4px 0;')
        elif tag == 'p':
            align = keep(st, ('text-align',))
            if z == 'contacts':
                s = txt(14, 22, T['colorTextBody'], 400, 'margin:0;')
            elif z in ('sp', 'warn'):
                muted = '#77767b' in st.lower()
                s = (txt(13, 20, T['colorTextSecondary']) if muted else txt(14, 22, T['colorTextHeading'])) + 'margin:2px 0;' + align
            else:
                s = txt(16, 24, T['colorTextBody'], 400, 'margin:0 0 16px 0;' + align + keep(st, ('margin-top',)))
        elif tag in ('ul', 'ol'):
            s = 'margin:0 0 16px 0;padding:0 0 0 22px;'
        elif tag == 'li':
            s = txt(16, 24, T['colorTextBody'], 400, 'margin:0 0 6px 0;')
        elif tag in ('b', 'strong'):
            s = f'font-weight:{STRONG};color:{T["colorTextHeading"]};'
        elif tag == 'a':
            if 'button' in cls or 'border-radius' in st or 'border:' in st:
                s = BUTTON
            else:
                s = f'color:{T["colorLink"]};text-decoration:underline;text-underline-offset:2px;'
        elif tag == 'hr':
            s = f'border:0;border-top:1px solid {T["colorSplit"]};height:0;margin:12px 0;'
        elif tag == 'table':
            s = 'width:100%;border-collapse:collapse;margin:0;'
        elif tag == 'td':
            s = keep(st, KEEP_TD) + 'padding-top:2px;padding-bottom:2px;'
        elif tag == 'img':
            s = ('display:block;width:100%;height:auto;border:0;border-radius:12px;margin:0 0 24px 0;' if 'content-image' in (a.get('src') or '')
                 else keep(st, ('max-width', 'vertical-align', 'width', 'height')) + 'border:0;')
        attrs = [(k, v) for k, v in attrs if k not in ('style', 'class')]
        if s is not None:
            attrs.append(('style', s))
        self.out.append('<' + tag + ''.join(f' {k}="{v}"' if v is not None else f' {k}' for k, v in attrs) + ('>' if tag not in VOID else '>'))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == 'div' and self.ctx:
            self.ctx.pop()
        if tag not in VOID:
            self.out.append(f'</{tag}>')

    def handle_data(self, d): self.out.append(d)
    def handle_entityref(self, n): self.out.append(f'&{n};')
    def handle_charref(self, n): self.out.append(f'&#{n};')
    def handle_comment(self, d): self.out.append(f'<!--{d}-->')


# Sample data for the preview, as in build.py; MERGE_TAGS=1 keeps the {{tags}} for the sending service (AWS SES).
S = B.SAMPLE
SAMPLE = {
    'customerName': S['customer_name'], 'organizationName': S['organization'], 'organizationAdmin': S['admin_name'],
    'userEmail': S['email'], 'supportEmail': 'support@skypace.com',
    'partnerName': 'Emma Collins', 'partnerEmail': 'emma.collins@skypace.com', 'partnerPhone': '+1 415 651 8445',
    'shipmentName': 'Rice to Rotterdam', 'shipmentId': S['shipment_id'], 'shipmentRequestId': 'SR-10482', 'rateRequestId': 'RR-1790',
    'shipmentReferenceNumber': 'SR736548', 'carrierReferenceNumber': 'CR746394',
    'origin': S['origin'], 'destination': S['destination'], 'scac': 'MAEU', 'mainVessel': 'Maersk Kendal / 412W',
    'containers': S['containers'], 'departureTime': '8 Mar 2026, 08:00', 'arrivalTime': '24 Mar 2026, 14:00', 'fromDate': '8 Mar 2026, 08:00',
    'cargoReadyDate': '2 Mar 2026', 'documentCutoff': '5 Mar 2026, 17:00',
    'containerTerminalName': 'Port Newark Container Terminal',
    'containerTerminalUpdates': 'Container MSKU4410937 is available for pickup at Port Newark Container Terminal from 10 Mar 2026, 08:00.',
    'note': 'We could not verify the company details you provided.',
    'contactInformation': 'support@skypace.com, +1 415 651 8445',
    'cancelReason': 'The cargo ready date was moved and the booking is no longer needed.',
    'answerBlock': '<p>We have reviewed your request. The rates for New York, US to Rotterdam, NL are now available in your account.</p>',
    'scheduleUpdates': '<ul><li><b>ETD:</b> 11 Mar 2026, 08:00</li><li><b>ETA:</b> 27 Mar 2026, 14:00</li></ul>',
    'requiredActionNotes': '<ul><li><b>Commercial invoice:</b> upload it by 5 Mar 2026.</li><li><b>VGM:</b> provide the verified gross mass for every container.</li></ul>',
}
DOMAIN = 'app.skypace.com'


def fill(t):
    """Puts the sample values into every {{tag}} and ${domain_name} of a template (subject and HTML)."""
    if os.environ.get('MERGE_TAGS'):
        return t
    sub = lambda v: re.sub(r'\{\{(\w+)\}\}', lambda m: SAMPLE.get(m.group(1), m.group(0)), v).replace('${domain_name}', DOMAIN)
    return {**t, 'HtmlPart': sub(t['HtmlPart']), 'SubjectPart': sub(t['SubjectPart'])}


def contacts_box(m):
    """The contacts block as the shared help box from build.py: company name, address and phone, the email as a button."""
    inner = m.group(1)
    title = re.search(r'<h2[^>]*>(.*?)</h2>', inner, re.S).group(1).strip()
    lines, btn = [], None
    for para in re.findall(r'<p[^>]*>(.*?)</p>', inner, re.S):
        a = re.search(r'<a [^>]*href="([^"]*)"[^>]*>(.*?)</a>', para, re.S)
        if a and btn is None:
            btn = (a.group(2).strip(), a.group(1))
        else:
            lines.append(para.strip())
    box = B.help_box(title, lines, *(btn or ('', '#')))
    return f'<div style="margin:12px 0 28px 0;">{box}</div>'


def restyle(html):
    boxes = []  # built boxes are set aside so the parser below doesn't restyle them

    def stash(m):
        boxes.append(contacts_box(m))
        return f'<!--contacts:{len(boxes) - 1}-->'
    html = re.sub(r'<div class="contacts">(.*?)</div>', stash, html, flags=re.S)
    p = Restyle(); p.feed(html); p.close()
    return re.sub(r'<!--contacts:(\d+)-->', lambda m: boxes[int(m.group(1))], ''.join(p.out))


# header and footer: the shared ones from build.py (logo on top; socials, links and legal below), as in every new email
def new_html(t):
    raw = t['HtmlPart'].replace('/n', '\n')
    body, _ = body_of(raw)
    rows = f'<tr><td class="px" style="padding:{B.PAD}px {B.PAD}px {B.PAD}px {B.PAD}px;{txt(16, 24, T["colorTextBody"])}">{restyle(body)}</td></tr>'
    return B.shell(t['SubjectPart'].strip(), '', rows)


def text(html):
    """Visible text of the content area, to prove the new version says exactly the same."""
    h = re.sub(r'<(style|title|head)[^>]*>.*?</\1>', ' ', html, flags=re.S)
    h = re.sub(r'<!--.*?-->', ' ', h, flags=re.S)
    h = unescape(re.sub(r'<[^>]+>', ' ', h)).replace('\u034f', ' ').replace('\u2007', ' ')  # preheader filler is invisible
    return re.sub(r'\s+', ' ', h).strip()


# ---------- New dispatch order (Figma Skypace | Shipments 10460:268786 old, 10460:267321 new) ----------
DO_ROWS = [('Container', 'MSKU1234567 - 20′ ST'), ('Empty pickup', 'Integrated Industries'),
           ('Empty drop', 'Thu 28 May, 07:00–08:00'), ('Full pickup', 'Fri 29 May, 10:00–11:00'),
           ('Loading location', 'Intertape Polymer Group, Neenah'), ('Full return', 'Chicago CSX 59th Street Ramp')]
DO_SUBJECT = 'New dispatch order ID-9984'


def ts(size, lh, color, weight=400, extra=''):
    """Exact type from the Figma frame (no Ant scale rounding)."""
    return (f'font-family:{B.FONT};font-size:{size}px;line-height:{lh}px;color:{color};font-weight:{weight};'
            f'mso-line-height-rule:exactly;{extra}')


def do_panel(cap, val, lab, line, bg=''):
    """Order panel: caption + carrier on top, then label / value rows split by hairlines."""
    rows = ''.join(
        f'<tr><td valign="top" style="padding:6px 12px 6px 0;border-top:1px solid {line};{lab}">{k}</td>'
        f'<td valign="top" align="right" style="padding:6px 0;border-top:1px solid {line};text-align:right;{val}">{v}</td></tr>'
        for k, v in DO_ROWS)
    return B.table(
        f'<tr><td style="{bg}border:1px solid {T["colorBorderSecondary"]};border-radius:12px;padding:12px 16px;">'
        + B.table(f'<tr><td valign="middle" style="padding:0 8px 8px 0;{cap}">DISPATCH ORDER ID-9984</td>'
                  f'<td valign="middle" align="right" style="padding:0 0 8px 0;text-align:right;{val}">FastFreight LLC</td></tr>' + rows)
        + '</td></tr>')


def dispatch_old():
    """As sent today: the production header and footer around the order panel and a pill button."""
    navy, sec, ter = '#323656', '#555a75', '#6a6f88'
    body = (f'<div class="content"> <h1>Dear John Doe,</h1> '
            f'<p>Dispatch order DO-0019984 for MSKU1234567 is attached. Please confirm by Wed 27 May 18:00.</p> '
            + do_card()
            + ' <a href="https://app.skypace.com/dispatches/ID-9984" style="text-decoration: none; color:#202122; font-weight: 600; '
              'border-radius: 360px; border: 2px solid #202122; padding: 11px 30px 12px 30px; display: inline-block; margin-top:20px;">'
              'Confirm dispatch order</a> </div> '
              '<div class="contacts"> <h2>Skypace</h2> <p>7915 FM 1960 Houston, ste 224 TX 77070, USA</p> <p>+1 832 982 1717</p> '
              '<p><a href="mailto:bookings.us@skypace.com" style="color:#202122;">bookings.us@skypace.com</a></p> </div> ')
    links = ('<a href="https://www.skypace.com/terms-and-conditions">Terms and Conditions (Service)</a> '
             '<a href="https://www.skypace.com/termsofuse">Terms of Use</a> '
             '<a href="https://www.skypace.com/privacy">Privacy Policy</a> '
             '<a href="https://www.skypace.com/gdpr-disclaimer">GDPR Disclaimer</a>')
    foot = re.sub(r'(<div class="footer-links">).*?(</div>)', lambda m: m.group(1) + ' ' + links + ' ' + m.group(2), FOOTER, flags=re.S)
    html = HEADER + ' ' + body + foot
    return html.replace('</head>', f'<title>{DO_SUBJECT}</title></head>', 1) if '<title>' not in html else html


def do_card():
    """The order as the shipment card: label over the ID with the carrier on the right, a hairline, the moves on the
    route rail (empty pickup, empty drop, full pickup, full return), then container and loading location as facts."""
    d = dict(DO_ROWS)
    return B.card(B.card_title('Dispatch order', 'ID-9984', B.carrier('FastFreight LLC')) + B.hairline('0 0 12px 0')
                  + B.rail([('Empty pickup', d['Empty pickup']), ('Empty drop', d['Empty drop']),
                            ('Full pickup', d['Full pickup']), ('Full return', d['Full return'])])
                  + B.card_grid([('Container', d['Container']), ('Loading location', d['Loading location'])], widths=[40, 60]), mb=0)


def dispatch_new():
    """Shared Skypace design, laid out as the Figma frame: centered title over a hairline, greeting, order panel,
    confirm prompt, small navy button, help box with a text link, one-line legal footer."""
    navy, body_c, sec, ter, split = T['colorTextHeading'], T['colorTextBody'], T['colorTextSecondary'], T['colorTextTertiary'], T['colorSplit']
    gap = lambda px=12: f'<tr><td height="{px}" style="height:{px}px;line-height:{px}px;font-size:{px}px;">&nbsp;</td></tr>'
    row = lambda html: f'<tr><td>{html}</td></tr>'
    help_box = B.table(
        f'<tr><td class="panel" style="background:{T["colorFillQuaternary"]};border:1px solid {T["colorBorderSecondary"]};border-radius:12px;padding:12px 16px;">'
        + B.table(f'<tr><td class="stack" valign="middle"><p style="margin:0;{ts(13, 22, navy, 600)}">Questions about this order?</p>'
                  f'<p style="margin:0;{ts(12, 18, sec)}">Call <a href="{B.C["phone_href"]}" style="color:{sec};text-decoration:none;white-space:nowrap;">+1 415 651 8445</a> - Mon–Fri, 08:00–17:00 PT</p></td>'
                  f'<td class="stack" valign="middle" align="right" style="text-align:right;white-space:nowrap;padding-left:12px;">'
                  f'<a href="{B.C["contact"]}" target="_blank" style="{ts(13, 22, navy, 600, "text-decoration:none;")}">Contact us</a></td></tr>')
        + '</td></tr>')
    button = (f'<a href="https://app.skypace.com/dispatches/ID-9984" target="_blank" class="es-button" style="display:inline-block;'
              f'background:{T["colorBgSolid"]};border:1px solid {T["colorBgSolid"]};border-radius:6px;padding:5px 15px;'
              f'{ts(14, 20, "#ffffff", 400, "text-decoration:none;")}">Confirm dispatch order</a>')
    inner = B.table(
        f'<tr><td align="center" style="padding:24px 0 10px 0;text-align:center;{ts(20, 28, navy, 600)}">New dispatch order</td></tr>'
        f'<tr><td height="1" style="height:1px;line-height:1px;font-size:1px;background:{split};">&nbsp;</td></tr>' + gap()
        + row(f'<p style="margin:0;{ts(14, 22, navy, 600)}">Hi Mike,</p>') + gap()
        + row(f'<p style="margin:0;{ts(14, 22, body_c)}">Dispatch order ID-9984 for MSKU1234567 is attached. Please confirm by Wed 27 May 18:00.</p>') + gap()
        + row(do_card()) + gap()
        + row(f'<p style="margin:0;{ts(14, 22, navy, 600)}">Please confirm the order:</p>') + gap()
        + row(button) + gap() + row(help_box))
    rows = f'<tr><td class="px" style="padding:24px;">{inner}</td></tr>'
    foot = (f'<tr><td class="px" style="padding:16px 24px 0 24px;{ts(11, 18, ter)}">'
            f'© 2026 Maxton Shipping Inc. dba Skypace - 3555 Cincinnati Avenue, Rocklin, CA 95765</td></tr>')
    return B.shell(DO_SUBJECT, 'Dispatch order ID-9984 for MSKU1234567 is attached. Please confirm by Wed 27 May 18:00.', rows, foot)


if __name__ == '__main__':
    items, diffs = [], []
    for f in sorted(src.glob('email-template-*')):
        t = fill(json.loads(f.read_text()))
        name = t['TemplateName']
        old = old_html(t['HtmlPart'])
        if '<title>' not in old:
            old = old.replace('</head>', f'<title>{t["SubjectPart"].strip()}</title></head>', 1)
        (out / f'{name}.html').write_text(old)
        new = new_html(t)
        (out / 'new' / f'{name}.html').write_text(new)
        # same text in the content area, old vs new (header and footer are the shared build.py ones now)
        body = body_of(t['HtmlPart'].replace('/n', '\n'))[0]
        o, n = text(body), text(restyle(body))
        if o != n:
            diffs.append((name, o, n))
        items.append({'group': group(name), 'file': f'production/new/{name}.html', 'old': f'production/{name}.html',
                      'name': f'{name}: {re.sub(r"\s+", " ", t["SubjectPart"]).strip()}'})
    (out / 'NewDispatchOrder.html').write_text(dispatch_old())
    (out / 'new' / 'NewDispatchOrder.html').write_text(dispatch_new())
    items.append({'group': 'Production: Dispatch', 'file': 'production/new/NewDispatchOrder.html', 'old': 'production/NewDispatchOrder.html',
                  'name': f'NewDispatchOrder: {DO_SUBJECT}'})
    order = ['Production: Account', 'Production: Rates', 'Production: Shipments', 'Production: Containers', 'Production: Dispatch']
    items.sort(key=lambda x: (order.index(x['group']), x['file']))
    (out / 'manifest.json').write_text(json.dumps(items, indent=1))
    print(f'{len(items)} production emails built (old + new)')
    for name, o, n in diffs:
        print(f'TEXT DIFFERS: {name}\n  old: {o[:300]}\n  new: {n[:300]}')
