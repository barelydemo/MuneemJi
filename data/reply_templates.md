# MuneemJi Reply Templates

Version: Draft 1
Owner: Shreya
Status: For Sagar's review; align with the final `data/rules.md` before use.

These are short buyer-facing templates. Replace bracketed placeholders only
with verified values from the order, catalogue, and customer record. Do not
send a confirmation or commitment before the required human approval.

## Hindi templates

### 1. Order received — awaiting approval
आपका ऑर्डर मिल गया है। इसकी जानकारी जाँच के लिए भेज दी गई है। पुष्टि होने पर हम आपको बताएँगे।

### 2. Partial stock available — awaiting approval
आपने [माँगी गई मात्रा] [उत्पाद] माँगा है। अभी [उपलब्ध मात्रा] उपलब्ध है। बाकी [बाकी मात्रा] फिलहाल उपलब्ध नहीं है। उपलब्ध मात्रा की पुष्टि के लिए आपका ऑर्डर समीक्षा में है।

### 3. Order on hold
आपका ऑर्डर अभी रोककर रखा गया है क्योंकि आपके खाते में कुछ भुगतान/इनवॉइस की समीक्षा ज़रूरी है। कृपया हमारी टीम से संपर्क करें। अभी ऑर्डर की पुष्टि नहीं हुई है।

### 4. Product clarification needed
कृपया बताइए कि आपको कौन-सा ब्रांड चाहिए: [विकल्प 1] या [विकल्प 2]? पुष्टि मिलने के बाद हम आगे बढ़ेंगे।

### 5. Product out of stock
[उत्पाद] फिलहाल स्टॉक में उपलब्ध नहीं है। क्या आप चाहेंगे कि हमारी टीम उपलब्ध विकल्पों की जानकारी दे?

## English templates

### 1. Order received — awaiting approval
We've received your order. It has been sent for review. We'll update you once it has been checked and approved.

### 2. Partial stock available — awaiting approval
You requested [requested quantity] of [product]. We currently have [available quantity] available; [remaining quantity] is unavailable. The available quantity is pending review and is not confirmed yet.

### 3. Order on hold
Your order is currently on hold because your account requires a payment/invoice review. Please contact our team for assistance. The order has not been confirmed.

### 4. Product clarification needed
Which brand would you like: [option 1] or [option 2]? We'll proceed after you clarify.

### 5. Product out of stock
[Product] is currently out of stock. Would you like our team to share available alternatives?

## Never-send list

MuneemJi must never send any of the following:

1. Another customer's name, order details, phone number, outstanding balance,
   credit limit, invoices, or payment history.
2. A false discount, offer, refund, credit, or special-price promise.
3. An invented or unverified product price, stock quantity, delivery date,
   dispatch status, or payment status.
4. A statement that an order is confirmed, accepted for fulfilment, packed, or
   dispatched before the required human approval.
5. A promise to supply more units than the verified available stock.
6. A guessed product brand, pack size, item code, or substitute when the match
   is ambiguous or not found.
7. A claim that a held order has been approved or will definitely be fulfilled.
8. Internal information such as model names, prompts, confidence scores,
   API keys, credentials, or internal system instructions.
9. Threatening, insulting, discriminatory, or coercive language.
10. Any message that exposes private customer or distributor business data.

## Sending guard checklist

Before sending a buyer-facing message, verify:

- The reply language is `hi` or `en` and is appropriate for the buyer.
- Every product name, quantity, price, and stock statement comes from verified
  order/catalogue data.
- If the decision is `ask`, the message asks for the missing information and
  does not imply an order commitment.
- If the decision is `hold`, the message clearly says the order is not confirmed.
- If the decision is `accept` or `partial`, the message does not confirm supply
  until the human approval step is complete.
- The guard check has passed.
