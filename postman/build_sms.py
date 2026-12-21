"""Builds the SpringEdge SMS API Postman collection + shared SpringEdge environment.
Run: python3 -I postman/build_sms.py   -> postman/SpringEdge-SMS-API.postman_collection.json, postman/SpringEdge.postman_environment.json"""
import json
import runpy
import os
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
NS = uuid.UUID("9c3e2b1a-8f4d-4c9a-b71e-2a5f6c8d3e40")


def uid(s):
    return str(uuid.uuid5(NS, s))


COMMON_TEST = """pm.test("HTTP 200", function () {
  pm.response.to.have.status(200);
});
let j;
pm.test("Reply is JSON", function () {
  j = pm.response.json();
});
pm.test("No error field", function () {
  pm.expect(j, "Reply was not JSON").to.not.be.undefined;
  const err = typeof j === "object" && j !== null && !Array.isArray(j) ? j.error : (typeof j === "string" ? j : undefined);
  pm.expect(err, err ? "SpringEdge error: " + err : "Unexpected error").to.be.undefined;
});"""

SEND_TEST = COMMON_TEST + """
pm.test("Has groupID and MessageIDs", function () {
  pm.expect(j).to.be.an("object");
  pm.expect(j.groupID, "groupID missing").to.not.be.undefined;
  pm.expect(j.MessageIDs, "MessageIDs missing").to.not.be.undefined;
  const ids = Array.isArray(j.MessageIDs)
    ? j.MessageIDs.map(function (x) { return String(x).trim(); }).filter(Boolean)
    : String(j.MessageIDs).split(",").map(function (x) { return x.trim(); }).filter(Boolean);
  pm.expect(ids.length, "MessageIDs is empty").to.be.above(0);
  pm.collectionVariables.set("groupId", String(j.groupID));
  pm.collectionVariables.set("messageId", ids[0]);
});"""

CREDIT_TEST = COMMON_TEST + """
pm.test("credits is a number", function () {
  pm.expect(j).to.be.an("object");
  pm.expect(j.credits).to.be.a("number");
});"""

HEADERS_TEST = COMMON_TEST + """
pm.test("headers is an array", function () {
  pm.expect(j).to.be.an("object");
  pm.expect(j.headers).to.be.an("array");
});"""

TEMPLATES_TEST = COMMON_TEST + """
pm.test("templates is an array", function () {
  pm.expect(j).to.be.an("object");
  pm.expect(j.templates).to.be.an("array");
});"""

STATUS_TEST = COMMON_TEST + """
pm.test("status field is present", function () {
  pm.expect(j).to.be.an("object");
  pm.expect(j.status).to.be.a("string").and.not.empty;
});"""

GROUP_STATUS_TEST = COMMON_TEST + """
pm.test("Reply is an array of message statuses", function () {
  pm.expect(j).to.be.an("array").and.not.empty;
  j.forEach(function (row) {
    pm.expect(row).to.be.an("object");
    pm.expect(row.status).to.be.a("string").and.not.empty;
  });
});"""


def url(endpoint, query=None):
    path = "/" + endpoint.strip("/")
    raw = "{{smsBaseUrl}}" + path
    u = {
        "raw": raw + ("?" + "&".join(f"{q['key']}={q['value']}" for q in query if not q.get("disabled")) if query else ""),
        "host": ["{{smsBaseUrl}}"],
        "path": [p for p in endpoint.strip("/").split("/")],
    }
    if query:
        u["query"] = query
    return u


def example(name, body, code=200, preview="json"):
    status_map = {200: "OK", 403: "Forbidden", 429: "Too Many Requests"}
    content_type = "application/json" if preview == "json" else "text/plain"
    text = json.dumps(body, indent=2, ensure_ascii=False) if preview == "json" else str(body)
    return {
        "name": name,
        "status": status_map.get(code, str(code)),
        "code": code,
        "header": [{"key": "Content-Type", "value": content_type}],
        "body": text,
        "_postman_previewlanguage": preview,
    }


def form_req(name, endpoint, fields, desc, test, examples=None):
    urlencoded = [
        {"key": "apikey", "value": "{{apiKey}}", "type": "text", "description": "Your SpringEdge API key."},
        {"key": "format", "value": "json", "type": "text", "description": "Requests a JSON reply (default is XML)."},
    ]
    for f in fields:
        entry = {"key": f[0], "value": f[1], "type": "text"}
        if len(f) > 2:
            entry["description"] = f[2]
        urlencoded.append(entry)
    item = {
        "name": name,
        "id": uid(name),
        "request": {
            "method": "POST",
            "header": [
                {"key": "Content-Type", "value": "application/x-www-form-urlencoded"},
                {"key": "Accept", "value": "application/json"},
            ],
            "body": {"mode": "urlencoded", "urlencoded": urlencoded},
            "url": url(endpoint),
            "description": desc,
        },
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": test.split("\n")}}],
    }
    if examples:
        item["response"] = examples
    return item


folders = []

folders.append({
    "name": "1. Check your setup (free, sends nothing)",
    "id": uid("f1"),
    "description": "Run these first. They cost no credits and verify your API key, sender IDs and approved DLT templates.",
    "item": [
        form_req(
            "Credit balance",
            "status/credit",
            [],
            "Returns your remaining SMS credits. A zero balance returns 'Invalid Credentials or Inactive Account'.",
            CREDIT_TEST,
            examples=[
                example("Credits available", {"credits": 101}),
                example("Bad key or zero balance", {"error": "Invalid Credentials or Inactive Account"}),
            ],
        ),
        form_req(
            "Sender IDs",
            "web/get_headers",
            [],
            "Lists all sender IDs (headers) on your account with their route type (Transactional or Promotional) and template count.",
            HEADERS_TEST,
            examples=[
                example("Sender list", {
                    "headers": [
                        {"header_name": "SEDEMO", "type": "Transactional", "templates": 5},
                        {"header_name": "624262", "type": "Promotional", "templates": 1},
                    ]
                }),
                example("Invalid key", {"error": "Invalid API Key"}),
            ],
        ),
        form_req(
            "Templates of a sender ID",
            "web/get_templates",
            [("sender", "{{sender}}", "Approved sender ID (header name).")],
            "Lists the approved DLT templates for {{sender}}. Use {#var#} placeholders (up to 30 characters each) when sending.",
            TEMPLATES_TEST,
            examples=[
                example("Templates for SEDEMO", {
                    "header_name": "SEDEMO",
                    "templates": [
                        {"template_text": "Your OTP is {#var#}. Do not share it."},
                        {"template_text": "A note has just been added to your order No. {#var#} {#var#}"},
                        {"template_text": "{#var#}, आपका ऑर्डर {#var#} भेज दिया गया है - Spring Edge"},
                    ],
                }),
                example("Unknown sender ID", {"error": "Invalid Sender ID"}),
            ],
        ),
    ],
})

folders.append({
    "name": "2. Send SMS (costs credits)",
    "id": uid("f2"),
    "description": "Each request sends SMS through POST /web/send and saves groupId and the first messageId in collection variables for Folder 3.\n\nThe text must match an approved DLT template of {{sender}} exactly. Promotional SMS only go out between 9 AM and 9 PM India time.",
    "item": [
        form_req(
            "Send one SMS",
            "web/send",
            [
                ("sender", "{{sender}}", "Approved sender ID (header name)."),
                ("to", "{{to}}", "Recipient Indian mobile number (91XXXXXXXXXX)."),
                ("message", "{{message}}", "Text matching an approved template of sender."),
            ],
            "Sends a single English/GSM SMS (up to 2,800 characters; 160 chars in 1 part, then 153 per part).",
            SEND_TEST,
            examples=[
                example("Accepted", {"groupID": 61, "MessageIDs": "61-1", "status": "AWAITED-DLR"}),
                example("Template mismatch", {"error": "Invalid Template Match"}),
                example("Low balance", {"error": "Insufficent Funds"}),
            ],
        ),
        form_req(
            "Send to several numbers",
            "web/send",
            [
                ("sender", "{{sender}}", "Approved sender ID (header name)."),
                ("to", "{{to}},{{to2}}", "Comma-separated Indian mobile numbers (91XXXXXXXXXX)."),
                ("message", "{{message}}", "Text matching an approved template of sender."),
            ],
            "Sends the same message to multiple numbers separated by commas. Duplicate numbers in one request are sent once.",
            SEND_TEST,
            examples=[
                example("Accepted (comma string)", {"groupID": 62, "MessageIDs": "62-1,62-2", "status": "AWAITED-DLR"}),
                example("Accepted (array)", {"groupID": 62, "MessageIDs": ["62-1", "62-2"], "status": "AWAITED-DLR"}),
                example("Bad number", {"error": "Invalid Mobile Numbers"}),
            ],
        ),
        form_req(
            "Send in Hindi or another language",
            "web/send",
            [
                ("sender", "{{sender}}", "Approved sender ID (header name)."),
                ("to", "{{to}}", "Recipient Indian mobile number (91XXXXXXXXXX)."),
                ("message", "{{unicodeMessage}}", "Unicode text matching an approved template."),
                ("unicode", "1", "Required for Hindi or any text outside GSM 03.38."),
            ],
            "Sends a Unicode SMS (up to 1,400 characters; 70 chars in 1 part, then 67 per part). Always include unicode=1 for non-GSM text.",
            SEND_TEST,
            examples=[
                example("Accepted", {"groupID": 63, "MessageIDs": "63-1", "status": "AWAITED-DLR"}),
                example("Missing unicode=1", {"error": "Invalid Input Data"}),
            ],
        ),
        form_req(
            "Send with a delivery report",
            "web/send",
            [
                ("sender", "{{sender}}", "Approved sender ID (header name)."),
                ("to", "{{to}}", "Recipient Indian mobile number (91XXXXXXXXXX)."),
                ("message", "{{message}}", "Text matching an approved template of sender."),
                ("callbackurl", "{{callbackUrl}}", "Your http:// or https:// endpoint that receives GET delivery reports."),
                ("label", "{{label}}", "Tag (A-Z, a-z, 0-9, _, -) echoed back in the delivery callback. Required with callbackurl."),
            ],
            "Asks SpringEdge to send an HTTP GET delivery report to {{callbackUrl}} with status, label, recipient and messageid. label is required whenever callbackurl is set.",
            SEND_TEST,
            examples=[
                example("Accepted", {"groupID": 64, "MessageIDs": "64-1", "status": "AWAITED-DLR"}),
                example("Invalid label", {"error": "Invalid Label"}),
                example("Invalid callback URL", {"error": "Invalid callback URL"}),
            ],
        ),
    ],
})

folders.append({
    "name": "3. Delivery status (free)",
    "id": uid("f3"),
    "description": "Pull delivery status without waiting for a callback. Uses {{messageId}} and {{groupId}} saved automatically by Folder 2.",
    "item": [
        form_req(
            "Status of one message",
            "status/message",
            [("messageid", "{{messageId}}", "Single message ID from MessageIDs (e.g. 61-1).")],
            "Returns the delivery status and last update time (IST) for one message ID.",
            STATUS_TEST,
            examples=[
                example("Delivered", {
                    "id": "61-1",
                    "Recipient": "919876543210",
                    "status": "DELIVRD",
                    "UpdatedTime": "2026-12-17 22:24:37",
                }),
                example("Unknown message ID", {"error": "Invalid Message ID"}),
            ],
        ),
        form_req(
            "Status of a whole send",
            "status/group",
            [("messagegid", "{{groupId}}", "Group ID returned as groupID by web/send (e.g. 62).")],
            "Returns an array with the delivery status of every recipient in a send batch.",
            GROUP_STATUS_TEST,
            examples=[
                example("Group statuses", [
                    {"id": "62-1", "Recipient": "919876543210", "status": "DELIVRD", "UpdatedTime": "2026-12-17 22:24:37"},
                    {"id": "62-2", "Recipient": "919876543211", "status": "AWAITED-DLR", "UpdatedTime": "2026-12-17 22:24:38"},
                ]),
                example("Unknown group ID", {"error": "Invalid Group ID"}),
            ],
        ),
    ],
})

cb_query = [
    {"key": "status", "value": "DELIVRD"},
    {"key": "label", "value": "{{label}}"},
    {"key": "recipient", "value": "{{to}}"},
    {"key": "messageid", "value": "{{messageId}}"},
]
cb_raw = "{{callbackUrl}}?" + "&".join(f"{q['key']}={q['value']}" for q in cb_query)
cb_test = """pm.test("Your server answered 200", function () {
  pm.expect(pm.response.code).to.be.within(200, 299);
});"""

folders.append({
    "name": "4. Test your delivery-report URL (sends to YOUR server)",
    "id": uid("f4"),
    "description": "Sends a sample delivery-report GET request directly to {{callbackUrl}} (your server), not to SpringEdge, so you can test your handler locally or in staging.",
    "item": [
        {
            "name": "Delivery report callback",
            "id": uid("Delivery report callback"),
            "request": {
                "method": "GET",
                "auth": {"type": "noauth"},
                "header": [],
                "url": {
                    "raw": cb_raw,
                    "host": ["{{callbackUrl}}"],
                    "query": cb_query,
                },
                "description": "This is what SpringEdge sends to your callbackurl when you pass callbackurl and label on POST /web/send.\n\nQuery parameters sent by SpringEdge:\n- status: Delivery code (DELIVRD, UNDELIV, FAILED, etc.)\n- label: Your label from web/send\n- recipient: Recipient number (91XXXXXXXXXX)\n- messageid: Message ID for that recipient\n\nYour server must respond with HTTP 200.",
            },
            "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": cb_test.split("\n")}}],
            "response": [example("Callback accepted", "ok", code=200, preview="text")],
        }
    ],
})

ERRORS = """| Error text | Meaning | What to do |
|---|---|---|
| `Invalid API Key` | Key is missing, wrong or disabled | Check `apiKey` in your environment and in panel > API Keys |
| `Invalid Credentials or Inactive Account` | Key is wrong/inactive, or balance is 0 on `status/credit` | Verify your key and add credits if your balance is zero |
| `Invalid Input Data` | Required field missing, bad `format`, or Unicode text sent without `unicode=1` | Check all required fields and add `unicode=1` for non-GSM text |
| `Invalid Sender ID` | Sender ID is not registered or not active on your account | Run **Sender IDs** and pick an approved `sender` |
| `Invalid Template Match` | Text does not match an approved DLT template for `sender`, or a `{#var#}` is empty / over 30 chars | Run **Templates of a sender ID** and match the wording exactly |
| `Invalid Mobile Numbers` | Number is not an Indian mobile number (`91` + 10 digits starting 6-9) | Format numbers as `91XXXXXXXXXX`, separated by commas |
| `Insufficent Funds` / `Insufficient Funds` / `Insufficient Credits` | Not enough SMS credits for all parts and recipients | Recharge your SMS wallet in the SpringEdge panel |
| `Promo Time Exceeded` | Promotional SMS sent outside 9 AM to 9 PM India time (may return HTTP 403 or 200) | Send promotional SMS only between 09:00 and 21:00 IST |
| `Invalid Label` | `label` has spaces or characters outside `A-Z`, `a-z`, `0-9`, `_`, `-` | Use only letters, digits, underscores or hyphens (1 to 100 chars) |
| `Invalid callback URL` | `callbackurl` is not a valid `http://` or `https://` URL | Provide a full `http://` or `https://` URL and include `label` |
| `Invalid Message ID` | No message found for `messageid` | Pass an ID from `MessageIDs` returned by `web/send` |
| `Invalid Group ID` | No batch found for `messagegid` | Pass the `groupID` returned by `web/send` |"""

STATUSES = """| Status | Meaning |
|---|---|
| `DELIVRD` | Delivered to the recipient's phone |
| `AWAITED-DLR` | Accepted by SpringEdge; waiting for the carrier's delivery report |
| `EXPIRED-DLR` | Carrier did not return a delivery report in time |
| `UNDELIV` | Not delivered (for example, phone switched off or unreachable) |
| `FAILED` | Delivery failed permanently |
| `EXPIRED` | Message expired before the phone could receive it |
| `REJECTD` | Rejected by the operator or DLT filter |
| `DNDNUMB` | Blocked because the number is on Do Not Disturb (DND) |
| `INVLD-NUM` | Invalid or inactive mobile number |"""

DESC = f"""Send transactional and promotional SMS in India through **SpringEdge** (web.springedge.com), check DLT senders and templates, and look up delivery reports.

## Start
1. Import this collection and the **SpringEdge** environment, then select the **SpringEdge** environment.
2. Fill in **apiKey** (panel > API Keys), **sender** (an approved sender ID, e.g. `SEDEMO` on a demo/test account), **to** (an Indian mobile number like `919876543210`), and optionally **to2**, **message**, **unicodeMessage**, **callbackUrl**, **label**.
3. Run **1. Check your setup** to verify your key, balance, sender IDs and templates. Then run **2. Send SMS** and **3. Delivery status**.

## Rules
- **Base URL:** `https://web.springedge.com/api`
- **Method & body:** Every SpringEdge call is a form-encoded `POST` (`application/x-www-form-urlencoded`).
- **Auth & format:** Send `apikey` (`{{{{apiKey}}}}` from your environment) and `format=json` in the POST body of every request (without `format=json`, the API replies in XML). Never put the key in a header or client-side app.
- **Phone numbers:** Indian mobile numbers as `91XXXXXXXXXX`, comma-separated when sending to several numbers. Repeated number + message in one send is sent once.
- **DLT compliance:** Your `message` must match an approved DLT template of `sender` word for word. Each `{{#var#}}` slot holds 1 to 30 characters with no line breaks.
- **Unicode:** Add `unicode=1` whenever the text contains Hindi or other characters outside GSM 03.38. Max length is 2,800 chars (GSM) or 1,400 chars (Unicode).
- **Promotional hours:** Promotional SMS are accepted only between 9 AM and 9 PM India time (IST).
- **Rate limits:** 300 sends/min, 120 status/credit calls/min, and 60 headers+templates calls/min per key. Exceeding a limit returns HTTP `429` with a `Retry-After` header.
- **Error format:** API errors usually return HTTP `200` with `{{"error": "..."}}`. Always inspect the JSON body for an `error` field.

## Errors
{ERRORS}

## Delivery statuses
{STATUSES}

## Delivery callbacks
Pass both `callbackurl` and `label` in `POST /web/send` to receive live delivery updates. SpringEdge sends an HTTP `GET` request to your `callbackurl` with query parameters `status`, `label`, `recipient`, and `messageid`. SpringEdge only calls back when `label` is provided, and your server must respond with HTTP `200`.

Made from the SpringEdge SMS API documentation (December 2026)."""

collection = {
    "info": {
        "_postman_id": uid("collection"),
        "name": "SpringEdge SMS API",
        "description": DESC,
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [
        {"key": "smsBaseUrl", "value": "https://web.springedge.com/api"},
        {"key": "messageId", "value": ""},
        {"key": "groupId", "value": ""},
    ],
    "item": folders,
}

# WhatsApp keys come from the WhatsApp generator (running it also rebuilds the WhatsApp collection).
wa_env = runpy.run_path(os.path.join(HERE, "build_whatsapp.py"))["env"]

wa_values = wa_env.get("values", [])
wa_by_key = {v["key"]: v for v in wa_values if isinstance(v, dict) and "key" in v}
to_entry = dict(wa_by_key.get("to", {"key": "to", "value": "", "type": "default", "enabled": True}))

env_values = [
    {"key": "apiKey", "value": "", "type": "secret", "enabled": True},
    {"key": "smsBaseUrl", "value": "https://web.springedge.com/api", "type": "default", "enabled": True},
    {"key": "sender", "value": "", "type": "default", "enabled": True},
    to_entry,
    {"key": "to2", "value": "", "type": "default", "enabled": True},
    {"key": "message", "value": "", "type": "default", "enabled": True},
    {"key": "unicodeMessage", "value": "", "type": "default", "enabled": True},
    {"key": "callbackUrl", "value": "", "type": "default", "enabled": True},
    {"key": "label", "value": "order-1042", "type": "default", "enabled": True},
]
seen_keys = {v["key"] for v in env_values}
for v in wa_values:
    if isinstance(v, dict) and "key" in v and v["key"] != "apiKey" and v["key"] not in seen_keys:
        env_values.append(dict(v))
        seen_keys.add(v["key"])

env = {
    "id": uid("env"),
    "name": "SpringEdge",
    "values": env_values,
    "_postman_variable_scope": "environment",
}

with open(os.path.join(HERE, "SpringEdge-SMS-API.postman_collection.json"), "w", encoding="utf-8") as f:
    json.dump(collection, f, indent=2, ensure_ascii=False)
with open(os.path.join(HERE, "SpringEdge.postman_environment.json"), "w", encoding="utf-8") as f:
    json.dump(env, f, indent=2, ensure_ascii=False)

print("requests:", sum(len(x["item"]) for x in folders))
