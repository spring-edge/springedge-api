#!/usr/bin/env bash
# Runs both Postman collections against the mock SpringEdge API (nothing real is sent), then checks that
# the SMS delivery reports and signed WhatsApp webhooks reached the local receiver. Needs Node 18+ and `npm ci`.
set -euo pipefail
cd "$(dirname "$0")/.."
MOCK_PORT=${MOCK_PORT:-8787}
HOOK_PORT=${HOOK_PORT:-8799}
MOCK="http://127.0.0.1:$MOCK_PORT"
HOOK="http://127.0.0.1:$HOOK_PORT"

node mock-server/server.mjs "$MOCK_PORT" >/dev/null & MOCK_PID=$!
PORT="$HOOK_PORT" node test/webhook-receiver.mjs & HOOK_PID=$!
trap 'kill $MOCK_PID $HOOK_PID 2>/dev/null || true' EXIT
for i in $(seq 1 40); do
  curl -s -o /dev/null "$MOCK/v1/__mock/stats" && curl -s -o /dev/null "$HOOK/stats" && break
  sleep 0.25
done
curl -s -X POST "$MOCK/v1/__mock/reset" -d '{}' >/dev/null

NEWMAN="npx --no-install newman run"
COMMON=(--env-var "apiKey=test-key" --bail failure --reporters cli --reporter-cli-no-assertions --reporter-cli-no-console)

echo "== SMS collection"
$NEWMAN postman/SpringEdge-SMS-API.postman_collection.json -e postman/SpringEdge.postman_environment.json "${COMMON[@]}" \
  --env-var "smsBaseUrl=$MOCK/api" --env-var "sender=SEDEMO" \
  --env-var "to=919876543210" --env-var "to2=919123456789" \
  --env-var "message=Your OTP is 482913. Do not share it." \
  --env-var "unicodeMessage=Asha, आपका ऑर्डर 1042 भेज दिया गया है - Spring Edge" \
  --env-var "callbackUrl=$HOOK/dlr" --env-var "label=postman-test"

echo "== WhatsApp collection"
$NEWMAN postman/SpringEdge-WhatsApp-API.postman_collection.json -e postman/SpringEdge.postman_environment.json "${COMMON[@]}" \
  --env-var "baseUrl=$MOCK/v1" --env-var "phoneNumberId=PNID-MOCK" --env-var "wabaId=WABA-MOCK" \
  --env-var "to=919876543210" --env-var "languageCode=en" \
  --env-var "templateName=order_update" --env-var "documentTemplateName=invoice_ready" \
  --env-var "buttonsTemplateName=festive_offer" --env-var "namedTemplateName=appointment_reminder" \
  --env-var "otpTemplateName=otp" --env-var "incomingMessageId=wamid.IN-1" --env-var "incomingMediaId=MEDIA-IN-1" \
  --env-var "webhookUrl=$HOOK/whatsapp" --env-var "signingSecret=mock-signing-secret"

sleep 0.5
node --input-type=module -e "
const s = await (await fetch('$HOOK/stats')).json();
const m = await (await fetch('$MOCK/v1/__mock/stats')).json();
const fail = (msg) => { console.error('FAIL: ' + msg); process.exit(1); };
if (s.bad !== 0) fail(s.bad + ' WhatsApp webhook(s) with a wrong signature');
if (s.ok < 5) fail('only ' + s.ok + ' signed WhatsApp webhooks arrived');
const real = s.dlr.filter((d) => d.label === 'postman-test' && /^\d+-\d+$/.test(d.messageid ?? ''));
if (real.length < 2) fail('expected the mock to call the delivery-report URL (got ' + s.dlr.length + ' calls)');
if (!m.smsSends) fail('no SMS reached the mock');
console.log('Receiver: ' + s.ok + ' signed WhatsApp webhooks, ' + s.dlr.length + ' SMS delivery reports; mock: ' + m.smsSends + ' SMS sends, ' + m.sends + ' WhatsApp sends');
"
