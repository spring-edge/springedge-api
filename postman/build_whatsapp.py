"""Builds the SpringEdge WhatsApp API Postman collection + environment from the official API document.
Run: python3 -I postman/build.py   -> postman/SpringEdge-WhatsApp-API.postman_collection.json, .postman_environment.json"""
import json, os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
NS = uuid.UUID("7d0c6a4e-2f7b-4c1e-9a55-5e1d8b6f0a11")
def uid(s): return str(uuid.uuid5(NS, s))

SAVE_ID = """pm.test("Accepted (HTTP 200)", function () { pm.response.to.have.status(200); });
const j = pm.response.json();
if (j.messages && j.messages[0] && j.messages[0].id) {
  pm.collectionVariables.set("messageId", j.messages[0].id);
  console.log("Saved messageId", j.messages[0].id);
}"""
OK200 = 'pm.test("HTTP 200", function () { pm.response.to.have.status(200); });'

def body_req(name, path, payload, desc, test=SAVE_ID, examples=None, method="POST", idem=True):
    headers = [{"key": "Content-Type", "value": "application/json"}]
    if idem:
        headers.append({"key": "Idempotency-Key", "value": "{{$randomUUID}}",
                        "description": "Different for each message (e.g. your order number + event). Resending with the same key returns the first message's ID and sends nothing again."})
    item = {"name": name, "id": uid(name),
            "request": {"method": method, "header": headers,
                        "body": {"mode": "raw", "raw": json.dumps(payload, indent=2, ensure_ascii=False), "options": {"raw": {"language": "json"}}},
                        "url": url(path), "description": desc},
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": test.split("\n")}}]}
    if examples: item["response"] = examples
    return item

def get_req(name, path, desc, test=OK200, query=None, accept=None):
    u = url(path, query)
    headers = [{"key": "Accept", "value": accept}] if accept else []
    return {"name": name, "id": uid(name), "request": {"method": "GET", "header": headers, "url": u, "description": desc},
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": test.split("\n")}}]}

def url(path, query=None):
    raw = "{{baseUrl}}" + path
    u = {"raw": raw + ("?" + "&".join(f"{q['key']}={q['value']}" for q in query if not q.get("disabled")) if query else ""),
         "host": ["{{baseUrl}}"], "path": [p for p in path.strip("/").split("/")]}
    if query: u["query"] = query
    return u

def example(name, status, code, body):
    return {"name": name, "status": "OK" if code == 200 else "Bad Request" if code == 400 else str(code), "code": code,
            "header": [{"key": "Content-Type", "value": "application/json"}], "body": json.dumps(body, indent=2, ensure_ascii=False),
            "_postman_previewlanguage": "json"}

def err(code, http, details, msg):
    return {"error": {"message": f"(#{code}) {msg}", "type": "OAuthException", "code": code,
                      "error_data": {"messaging_product": "whatsapp", "details": details}}}

ACCEPTED = {"messaging_product": "whatsapp", "contacts": [{"input": "919876543210", "wa_id": "919876543210"}],
            "messages": [{"id": "wamid.HBgM...", "message_status": "accepted"}]}
SESSION_OK = {"messaging_product": "whatsapp", "contacts": [{"input": "919876543210", "wa_id": "919876543210"}],
              "messages": [{"id": "wamid.HBgM..."}]}
TPL_EX = [example("Accepted", "OK", 200, ACCEPTED),
          example("Template not approved / wrong name or language (132001)", "", 400, err(132001, 400, "No approved template with that name and language.", "Template name does not exist in the translation")),
          example("Wrong number of values (132000)", "", 400, err(132000, 400, "The template has 2 variables, 1 value was given.", "Number of parameters does not match the expected number of params"))]
WIN_EX = [example("Sent", "OK", 200, SESSION_OK),
          example("24-hour window closed (131047)", "", 400, err(131047, 400, "The 24-hour window is closed: WhatsApp only allows a template until the customer writes again.", "Re-engagement message"))]
MSG = "/{{phoneNumberId}}/messages"
W24 = "\n\nOnly within 24 hours of the customer's last message (WhatsApp's rule). Outside it: error 131047, send a template instead."

def tpl(components, name="{{templateName}}", lang="{{languageCode}}", extra=None):
    p = {"messaging_product": "whatsapp", "to": "{{to}}", "type": "template",
         "template": {"name": name, "language": {"code": lang}}}
    if components is not None: p["template"]["components"] = components
    if extra: p.update(extra)
    return p

def msg(type_, content, extra=None):
    p = {"messaging_product": "whatsapp", "to": "{{to}}", "type": type_, type_: content}
    if extra: p.update(extra)
    return p

folders = []

folders.append({"name": "1. Check your setup (free, sends nothing)", "id": uid("f1"), "description":
    "Run these first. A 200 with your number means the API key and both IDs are right.\n\nError 190 = wrong key, WhatsApp not allowed on the key, or your IP is not allowed (panel > API Keys). Error 10 = WhatsApp is not enabled on the account.",
    "item": [
        get_req("List numbers", "/{{wabaId}}/phone_numbers", "Your WhatsApp numbers with their PHONE_NUMBER_ID, display name and quality rating.",
                OK200 + '\nconst d = pm.response.json().data || [];\npm.test("Your phoneNumberId is in this account", function () { pm.expect(d.map(n => String(n.id))).to.include(pm.collectionVariables.get("phoneNumberId") || pm.environment.get("phoneNumberId")); });'),
        get_req("List approved templates", "/{{wabaId}}/message_templates", "All templates at once, without pages. Filters: name (exact), status = APPROVED, PENDING, REJECTED or PAUSED.",
                query=[{"key": "status", "value": "APPROVED"}, {"key": "name", "value": "{{templateName}}", "disabled": True}]),
        get_req("Template by name", "/{{wabaId}}/message_templates", "One template, to see its variables, header and buttons before sending.",
                query=[{"key": "name", "value": "{{templateName}}"}]),
    ]})

folders.append({"name": "2. Send a template (any time)", "id": uid("f2"), "description":
    "Templates can be sent any time, also to people who never wrote to you. The template must be APPROVED (create it in the SpringEdge panel). Give a value for every variable, in order; values can't be empty.\n\nCharged at the template's category price. Refused requests are not charged; messages WhatsApp can't deliver are refunded.\n\nbiz_opaque_callback_data: your own reference (up to 512 characters); it comes back in delivery updates and status.",
    "item": [
        body_req("Template with text variables", MSG, tpl([{"type": "body", "parameters": [{"type": "text", "text": "Asha"}, {"type": "text", "text": "#1042"}]}],
                 extra={"biz_opaque_callback_data": "order-1042"}), "Body variables {{1}}, {{2}}... in order. Set templateName / languageCode in the environment.", examples=TPL_EX),
        body_req("Template with a PDF header", MSG, tpl([
            {"type": "header", "parameters": [{"type": "document", "document": {"link": "https://example.com/invoice-1042.pdf", "filename": "Invoice 1042.pdf"}}]},
            {"type": "body", "parameters": [{"type": "text", "text": "Asha"}]}], name="{{documentTemplateName}}"),
            "For a template with a Document header (set documentTemplateName). Use a public https link, or replace link with \"id\": \"{{mediaId}}\" from Upload a file. Image and video headers work the same way (type image / video)."),
        body_req("Template with an image header and buttons", MSG, tpl([
            {"type": "header", "parameters": [{"type": "image", "image": {"link": "https://example.com/offer.jpg"}}]},
            {"type": "body", "parameters": [{"type": "text", "text": "Asha"}]},
            {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": "offers/festive"}]},
            {"type": "button", "sub_type": "copy_code", "index": "1", "parameters": [{"type": "coupon_code", "coupon_code": "SAVE20"}]}], name="{{buttonsTemplateName}}"),
            "Set buttonsTemplateName. index is the button's place in the template, from 0. A website button's text replaces the variable at the end of its address. Buttons without a variable need nothing."),
        body_req("Template with named variables", MSG, tpl([{"type": "body", "parameters": [
            {"type": "text", "parameter_name": "first_name", "text": "Asha"}, {"type": "text", "parameter_name": "date", "text": "31 December"}]}], name="{{namedTemplateName}}"),
            "Set namedTemplateName. For templates that use names like {{first_name}} instead of numbers."),
        body_req("One-time password (authentication template)", MSG, tpl([
            {"type": "body", "parameters": [{"type": "text", "text": "482913"}]},
            {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": "482913"}]}], name="{{otpTemplateName}}"),
            "Give the code twice: in the body and in the copy-code button. Codes never show in your inbox or API logs."),
    ]})

folders.append({"name": "3. Send messages (24-hour window)", "id": uid("f3"), "description":
    "Text, files, buttons and everything else that isn't a template can only be sent within 24 hours of the customer's last message. To try these, first send a WhatsApp message from the test phone ({{to}}) to your business number." ,
    "item": [
        body_req("Text", MSG, msg("text", {"body": "Your order has shipped: https://example.com/track/1042", "preview_url": True}), "Up to 4,096 characters. preview_url shows a preview of the first link." + W24, examples=WIN_EX),
        body_req("Image", MSG, msg("image", {"link": "https://example.com/product.jpg", "caption": "Back in stock"}), "JPG or PNG, up to 5 MB. Public https link or \"id\" from Upload a file." + W24),
        body_req("Document", MSG, msg("document", {"link": "https://example.com/invoice-1042.pdf", "filename": "Invoice 1042.pdf", "caption": "Your invoice"}), "PDF, Word, Excel, PowerPoint or TXT, up to 100 MB by link." + W24),
        body_req("Video", MSG, msg("video", {"link": "https://example.com/how-to.mp4", "caption": "How to set it up"}), "MP4 or 3GP, up to 16 MB." + W24),
        body_req("Audio", MSG, msg("audio", {"link": "https://example.com/message.mp3"}), "MP3, M4A, AAC, AMR or OGG (Opus), up to 16 MB. No caption." + W24),
        body_req("Sticker", MSG, msg("sticker", {"link": "https://example.com/thanks.webp"}), "WebP, 512 x 512, up to 100 KB (animated 500 KB). By link only." + W24),
        body_req("Reply buttons", MSG, msg("interactive", {"type": "button", "body": {"text": "Is tomorrow good for delivery?"}, "action": {"buttons": [
            {"type": "reply", "reply": {"id": "delivery-yes", "title": "Yes"}}, {"type": "reply", "reply": {"id": "delivery-change", "title": "Change the date"}}]}}),
            "Up to 3 buttons, titles up to 20 characters. The customer's choice comes to your webhook with the id you gave it." + W24),
        body_req("List", MSG, msg("interactive", {"type": "list", "body": {"text": "What do you need help with?"}, "action": {"button": "Choose", "sections": [
            {"title": "Orders", "rows": [{"id": "track", "title": "Track my order"}, {"id": "return", "title": "Return an item", "description": "Within 7 days"}]}]}}),
            "Up to 10 choices in all, titles up to 24 characters." + W24),
        body_req("Link button", MSG, msg("interactive", {"type": "cta_url", "body": {"text": "Your bill is ready."}, "action": {"name": "cta_url", "parameters": {"display_text": "Pay now", "url": "https://example.com/pay/1042"}}}),
            "One button that opens a link." + W24),
        body_req("Location", MSG, msg("location", {"latitude": 12.9716, "longitude": 77.5946, "name": "Our store", "address": "MG Road, Bengaluru"}), "A map pin." + W24),
        body_req("Contacts", MSG, {"messaging_product": "whatsapp", "to": "{{to}}", "type": "contacts", "contacts": [
            {"name": {"formatted_name": "Ravi Kumar", "first_name": "Ravi"}, "phones": [{"phone": "+919800000000", "type": "WORK", "wa_id": "919800000000"}]}]}, "A contact card." + W24),
        body_req("Reply to a customer's message", MSG, {"messaging_product": "whatsapp", "to": "{{to}}", "context": {"message_id": "{{incomingMessageId}}"}, "type": "text", "text": {"body": "Yes, it's in stock."}},
            "Quotes the customer's message. Use the id your webhook got (set incomingMessageId)." + W24),
        body_req("React to a message", MSG, {"messaging_product": "whatsapp", "to": "{{to}}", "type": "reaction", "reaction": {"message_id": "{{incomingMessageId}}", "emoji": "\U0001F44D"}},
            "An empty emoji (\"\") removes the reaction." + W24),
    ]})

upload = {"name": "Upload a file", "id": uid("Upload a file"),
          "request": {"method": "POST", "header": [], "body": {"mode": "formdata", "formdata": [
              {"key": "messaging_product", "value": "whatsapp", "type": "text"},
              {"key": "file", "type": "file", "src": [], "description": "Choose a file: JPG, PNG, PDF, Word, Excel, PowerPoint, TXT, MP4, 3GP, MP3, M4A, AAC, AMR or OGG; up to 10 MB."}]},
              "url": url("/{{phoneNumberId}}/media"),
              "description": "For files without a public link. Upload once, then use the id in as many messages as you like, for 30 days (\"id\": \"{{mediaId}}\" instead of \"link\"). Stickers can't be uploaded: send them by link.\n\nNote: the id is only for sending. File details and Download work for files customers send you."},
          "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": (OK200 + '\nconst j = pm.response.json();\nif (j.id) { pm.collectionVariables.set("mediaId", j.id); console.log("Saved mediaId", j.id); }').split("\n")}}]}
folders.append({"name": "4. Files", "id": uid("f4"), "item": [
    upload,
    body_req("Send an uploaded file", MSG, msg("document", {"id": "{{mediaId}}", "filename": "Invoice 1042.pdf"}), "Uses the mediaId saved by Upload a file." + W24),
    get_req("File details (customer's file)", "/{{incomingMediaId}}", "Type and size of a file a customer sent (its id comes in your webhook). HTTP 404: no such file on your account. HTTP 503: WhatsApp hasn't handed it over yet, try again in a minute."),
    get_req("Download a customer's file", "/media/{{incomingMediaId}}", "Photos, videos, voice notes and documents customers send. Kept 90 days. In Postman use Send and Download.", accept="*/*"),
]})

folders.append({"name": "5. Status and read receipts", "id": uid("f5"), "item": [
    get_req("Message status", "/messages/{{messageId}}", "Latest status of a message you sent: sent, delivered, read or failed (a failed message also has errors). messageId is saved automatically by every send request. Use webhooks for live updates.",
            OK200 + '\npm.test("Has a status", function () { pm.expect(pm.response.json().status).to.be.oneOf(["sent","delivered","read","failed","accepted"]); });'),
    body_req("Mark as read", MSG, {"messaging_product": "whatsapp", "status": "read", "message_id": "{{incomingMessageId}}"},
             "Blue ticks on the customer's message and those before it; clears the chat's unread count in your inbox.", test=OK200, idem=False),
]})

SIGN = """// Signs the body like SpringEdge does: X-Hub-Signature-256 = sha256=HMAC-SHA256(raw body, signing secret).
const secret = pm.environment.get("signingSecret") || pm.collectionVariables.get("signingSecret");
// Fill in {{variables}} first, so the signature matches the body that is actually sent.
const body = pm.variables.replaceIn(pm.request.body.raw);
pm.request.body.update(body);
const sig = CryptoJS.HmacSHA256(body, secret).toString(CryptoJS.enc.Hex);
pm.request.headers.upsert({ key: "X-Hub-Signature-256", value: "sha256=" + sig });"""
def hook(name, value, desc):
    payload = {"object": "whatsapp_business_account", "entry": [{"id": "{{wabaId}}", "changes": [{"value": value, "field": "messages"}]}]}
    meta = {"display_phone_number": "919800000000", "phone_number_id": "{{phoneNumberId}}"}
    value.setdefault("messaging_product", "whatsapp"); value.setdefault("metadata", meta)
    return {"name": name, "id": uid(name), "request": {"method": "POST", "auth": {"type": "noauth"},
            "header": [{"key": "Content-Type", "value": "application/json"}],
            "body": {"mode": "raw", "raw": json.dumps(payload, indent=2, ensure_ascii=False), "options": {"raw": {"language": "json"}}},
            "url": {"raw": "{{webhookUrl}}", "host": ["{{webhookUrl}}"]}, "description": desc},
            "event": [{"listen": "prerequest", "script": {"type": "text/javascript", "exec": SIGN.split("\n")}},
                      {"listen": "test", "script": {"type": "text/javascript", "exec": ['pm.test("Your server answered 2xx", function () { pm.expect(pm.response.code).to.be.within(200, 299); });',
                                                                                         'pm.test("Within 10 seconds", function () { pm.expect(pm.response.responseTime).to.be.below(10000); });']}}]}
folders.append({"name": "6. Test your webhook (sends to YOUR server)", "id": uid("f6"), "description":
    "These send example events, signed like SpringEdge signs them, to {{webhookUrl}} (your server), so you can test your code before going live. They do not call SpringEdge.\n\nHow SpringEdge webhooks work: set the https address (port 443, no redirects) and get the signing secret under Webhook settings in the panel. Check X-Hub-Signature-256 = sha256= + HMAC-SHA256 of the raw body with the secret. Answer 2xx within 10 seconds; retries after about 1, 5 and 15 minutes. The same event can arrive twice and 'read' can come before 'delivered'. No hub.challenge step (use the panel's test button). No delivery updates for campaigns, inbox replies or automatic replies.",
    "item": [
        hook("Delivery update: delivered", {"statuses": [{"id": "wamid.HBgM...", "status": "delivered", "timestamp": "1765005302", "recipient_id": "919876543210",
              "pricing": {"billable": True, "pricing_model": "PMP", "category": "utility", "type": "regular"}, "biz_opaque_callback_data": "order-1042"}]},
             "Statuses: sent, delivered, read, failed (with errors; the charge is refunded)."),
        hook("Delivery update: failed", {"statuses": [{"id": "wamid.HBgM...", "status": "failed", "timestamp": "1765005303", "recipient_id": "919876543210",
              "errors": [{"code": 131026, "title": "Message undeliverable", "message": "Message undeliverable", "error_data": {"details": "Message Undeliverable."}}],
              "biz_opaque_callback_data": "order-1042"}]}, "A message that could not be delivered."),
        hook("Customer message: text", {"contacts": [{"profile": {"name": "Asha"}, "wa_id": "919876543210"}],
              "messages": [{"from": "919876543210", "id": "wamid.HBgN...", "timestamp": "1765005400", "type": "text", "text": {"body": "Where is my order?"}}]}, "A customer writes to you."),
        hook("Customer message: button reply", {"contacts": [{"profile": {"name": "Asha"}, "wa_id": "919876543210"}],
              "messages": [{"from": "919876543210", "id": "wamid.HBgN...", "timestamp": "1765005400", "context": {"from": "919800000000", "id": "wamid.HBgM..."},
                            "type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": "delivery-yes", "title": "Yes"}}}]},
             "The customer tapped a reply button (list choices come as list_reply; template quick replies as type button)."),
        hook("Customer message: photo", {"contacts": [{"profile": {"name": "Asha"}, "wa_id": "919876543210"}],
              "messages": [{"from": "919876543210", "id": "wamid.HBgN...", "timestamp": "1765005400", "type": "image",
                            "image": {"caption": "It arrived damaged", "mime_type": "image/jpeg", "sha256": "SfInY0gG...", "id": "1234567890"}}]},
             "Download it with 4. Files > Download a customer's file (set incomingMediaId to the image id)."),
    ]})

ERRORS = """| Code | HTTP | Meaning | What to do |
|---|---|---|---|
| 190 | 401 | API key wrong, deleted, limited to SMS, or not allowed from this IP | Check the key, its channels and allowed IPs on the API Keys page |
| 10 | 403 | WhatsApp isn't enabled on the account | Contact support |
| 4 | 429 | Too many calls in a minute (300 per key) | Wait the seconds in Retry-After |
| 100 | 400/404 | Something in the request is missing or wrong | error_data.details names the field |
| 131008 | 400 | A value the template needs is missing or empty | Give every header, body and button value |
| 132000 | 400 | More or fewer values than the template has variables | Match the template |
| 132001 | 400 | No approved template with that name and language | Check name, language code and status |
| 132012 | 400 | A value of the wrong kind, e.g. no image for an image header | Match the header type |
| 131047 | 400 | More than 24 hours since the customer last wrote | Send a template |
| 131050 | 400 | The customer opted out of marketing messages | Don't send them marketing templates |
| 131042 | 400 | Not enough balance | Add funds to your wallet |
| 133010 | 400 | The WhatsApp number isn't connected any more | Reconnect it under WhatsApp > Connections |
| 131026 | 400/webhook | Can't be delivered, e.g. not on WhatsApp | Check the number; don't keep retrying |
| 131049 | webhook | WhatsApp held back a marketing message | Try again after a day or more |
| 131053 | 400/webhook | WhatsApp couldn't fetch or use the file | Public link, right type and size |
| 131000 | 409/503/504 | No answer from WhatsApp, or an earlier request with the same Idempotency-Key has no result yet | It may have been sent: check the status before sending again |"""

DESC = f"""Send WhatsApp messages through **SpringEdge** (web.springedge.com) and get delivery updates and customers' replies on your webhook.

The API follows Meta's WhatsApp Cloud API: requests, replies, errors and webhooks are in Meta's format. Code written for Meta works by changing the address and the key.

## Start
1. Import this collection and the **SpringEdge WhatsApp** environment, select the environment.
2. Fill in the environment: **apiKey** (panel > API Keys, WhatsApp allowed), **phoneNumberId** and **wabaId** (panel > WhatsApp > Connections, or "Your IDs" in the API documentation), **to** (a test phone with country code, e.g. 919876543210), **templateName** and **languageCode** of an approved template (and documentTemplateName, buttonsTemplateName, namedTemplateName, otpTemplateName for the other template examples).
3. Run **1. Check your setup**. Then try **2. Send a template**.

The API key is sent in the `apikey` header (set once on the collection). `X-API-Key` and `Authorization: Bearer` work too. Keep the key on your server: never in a website's or app's own code.

## Rules
- Base URL `https://web.springedge.com/api/whatsapp/v1`, JSON in UTF-8, file uploads as form data.
- 300 calls a minute for each key (HTTP 429 with Retry-After beyond that).
- Numbers with the country code: 919876543210. Numbers outside India start with +, e.g. +6591234567: ten digits without it are read as an Indian mobile number.
- Templates can be sent any time; everything else only within 24 hours of the customer's last message.
- "accepted" means WhatsApp took the message, not that it was delivered. Every send saves its message id to {{{{messageId}}}} for **Message status**.
- **Idempotency-Key**: the send requests use a new random key each time. In your own code use a key per message (e.g. order number + event): sending again with the same key returns the first message's ID; nothing is sent or charged again. HTTP 409 means the first has no result yet.
- Messages you send by API also show in your inbox and API Message Logs; every call is in API Logs.

## Errors
Errors are in Meta's format; `error_data.details` says what was wrong in plain words.

{ERRORS}

Made from the SpringEdge WhatsApp API documentation (December 2026)."""

collection = {
    "info": {"_postman_id": uid("collection"), "name": "SpringEdge WhatsApp API", "description": DESC,
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "auth": {"type": "apikey", "apikey": [{"key": "key", "value": "apikey", "type": "string"},
                                          {"key": "value", "value": "{{apiKey}}", "type": "string"},
                                          {"key": "in", "value": "header", "type": "string"}]},
    "variable": [{"key": "baseUrl", "value": "https://web.springedge.com/api/whatsapp/v1"},
                 {"key": "messageId", "value": ""}, {"key": "mediaId", "value": ""}],
    "item": folders,
}
env = {"id": uid("env"), "name": "SpringEdge WhatsApp", "values": [
    {"key": "baseUrl", "value": "https://web.springedge.com/api/whatsapp/v1", "type": "default", "enabled": True},
    {"key": "apiKey", "value": "", "type": "secret", "enabled": True},
    {"key": "phoneNumberId", "value": "", "type": "default", "enabled": True},
    {"key": "wabaId", "value": "", "type": "default", "enabled": True},
    {"key": "to", "value": "", "type": "default", "enabled": True},
    {"key": "templateName", "value": "", "type": "default", "enabled": True},
    {"key": "languageCode", "value": "en", "type": "default", "enabled": True},
    {"key": "documentTemplateName", "value": "", "type": "default", "enabled": True},
    {"key": "buttonsTemplateName", "value": "", "type": "default", "enabled": True},
    {"key": "namedTemplateName", "value": "", "type": "default", "enabled": True},
    {"key": "otpTemplateName", "value": "", "type": "default", "enabled": True},
    {"key": "incomingMessageId", "value": "", "type": "default", "enabled": True},
    {"key": "incomingMediaId", "value": "", "type": "default", "enabled": True},
    {"key": "webhookUrl", "value": "", "type": "default", "enabled": True},
    {"key": "signingSecret", "value": "", "type": "secret", "enabled": True},
], "_postman_variable_scope": "environment"}

with open(os.path.join(HERE, "SpringEdge-WhatsApp-API.postman_collection.json"), "w", encoding="utf-8") as f:
    json.dump(collection, f, indent=2, ensure_ascii=False)
# The environment above is merged into the shared SpringEdge environment by build_sms.py.
print("requests:", sum(len(x["item"]) for x in folders))
