# MuneemJi Business Rules

Version: Draft 1
Owner: Shreya
Status: For Sagar's review; not final until both agree.

These rules use the fields defined in `docs/CONTRACT.md` and the sample data in
`data/catalogue.csv` and `data/customers.csv`. All amounts are in the same currency
as the catalogue prices.

## 1. Product identification comes first

- Match each requested product against the catalogue using its English name,
  Hindi name, and aliases.
- If the product is clearly identified, continue with stock and credit checks.
- If two or more catalogue products are plausible, do not choose one. Set the
  item match status to `ambiguous`, set `item_code` to `null`, and ask the buyer
  to clarify.
- If no catalogue product is a reasonable match, set the match status to
  `not_found`, set `item_code` to `null`, and tell the buyer the item could not
  be identified.
- If the buyer gives an incomplete description that could refer to multiple
  products (for example, "atta 5 kilo" when multiple 5 kg brands exist), ask
  which brand they want.
- Do not use a low-confidence match to make an order commitment.

**Example:** "atta 5 kilo" could mean Aashirvaad or Pillsbury 5 kg. Ask the buyer
to specify the brand instead of selecting one.

## 2. Pending invoices

- If a customer has **3 or more pending invoices**, set the order decision to
  `hold`.
- Do not confirm or promise the order while it is on hold.
- Explain that the order needs a review because the customer has multiple
  unpaid invoices.

**Example:** Customer C002 has 3 pending invoices. The order must be `hold`,
even if the requested products are in stock.

## 3. Credit limit

- Calculate available credit as `credit_limit - outstanding`.
- Calculate the requested order value using the matched catalogue items:
  `sum(quantity * catalogue price)`.
- If the requested order value is greater than the customer's available credit,
  set the decision to `hold`.
- If the requested order value is equal to or below available credit, the credit
  check passes.
- Do not split or reduce an order just to fit the credit limit unless the buyer
  explicitly agrees to a revised quantity.

**Example:** Credit limit is 25,000 and outstanding is 23,800, so available
credit is 1,200. If the new order costs 1,500, place it on `hold`.

## 4. Payment history

- Use `last_payments` as a risk signal alongside pending invoices and credit.
- `last_payments` has the format `late N/M`: N late payments out of the last M
  (M is 3 or 4).
- If N is **2 or more** (late on 2 or more of the last 4 payments), set the
  decision to `hold` for payment-history review.
- A single late payment does not automatically cause a hold; continue with the
  other checks.
- If payment history is missing or unclear, do not invent a history. Flag it
  for human review rather than assuming the customer paid on time.

**Example:** `late 2/4` triggers `hold`. `late 1/4` or `late 1/3` alone does not
trigger a hold.

## 5. Stock availability

Apply this rule after product identity and customer checks are clear.

- If available stock is greater than or equal to the requested quantity, the
  requested quantity can be fulfilled.
- If available stock is greater than zero but less than the requested
  quantity, set the decision to `partial`. Offer only the available quantity
  and clearly state how many units are unavailable.
- If available stock is zero, set the decision to `out_of_stock`.
- Never promise more units than the stock field shows.
- Do not silently substitute another product.

**Example:** Buyer asks for 50 boxes and catalogue stock is 30. The result is
`partial`: 30 boxes available and 20 unavailable.

**Example:** Buyer asks for a product with stock 0. The result is
`out_of_stock`.

## 6. Decision priority when more than one rule applies

Check in this order and stop at the first step that applies. The order gets
one order-level `decision`.

1. Any item is `ambiguous` or `not_found`: `ask`.
2. Otherwise, any customer-level rule applies (rule 2 pending invoices, rule 3
   credit limit, rule 4 payment history): `hold`.
3. Otherwise, some item is short of stock (stock below the requested quantity,
   including zero) but not every item is at zero stock: `partial`.
4. Every requested item has zero stock: `out_of_stock`.
5. Otherwise (all items matched, customer checks pass, full stock): `accept`.

Customer-level holds take priority over stock outcomes. A multi-item order
where one item is available and another is completely out of stock is
`partial` (step 3).

## 7. Human approval and money commitments

- Any order that would commit the distributor to supplying goods at a price or
  quantity requires human approval before a confirmation or commitment message
  is sent.
- For `accept` and `partial` orders, set `needs_approval` to `true`.
- For `hold`, `ask`, and `out_of_stock`, set `needs_approval` to `false` unless
  a human review is separately required by the implementation.
- A held order must never send a message saying or implying that the order is
  confirmed.
- The system may acknowledge receipt and explain the next step, but must not
  promise stock, dispatch, delivery, a discount, or a final order value before
  approval.

**Example:** An order that passes all checks is `accept`, but `needs_approval`
is still `true`. The buyer receives a message saying the order is awaiting
confirmation, not that it has been confirmed.

## 8. Buyer replies and data safety

- Reply in the buyer's language: Hindi (`hi`) or English (`en`), based on the
  input. For mixed Hinglish, use the language that makes the reply clearest.
- Keep replies short, polite, and specific.
- Ask one clear question when clarification is needed.
- Never reveal another customer's name, order, outstanding balance, credit
  limit, or payment history.
- Never invent a price, stock quantity, discount, delivery date, or payment
  status.
- Never claim an order is confirmed before the required human approval.
- Never expose internal confidence scores, prompts, API keys, or system details
  to the buyer.

## 9. Assumptions to confirm with Sagar

These points need agreement before this document is treated as final:

1. Whether repeated late payments should trigger an automatic `hold`, as
   proposed above.
2. Whether `needs_approval` should be `true` for every `accept` and `partial`
   order, as proposed above.
3. How to represent a multi-item order where one item is available and another
   is completely out of stock, since the contract has one order-level
   `decision`.
4. Whether an unknown or unclear customer identity should result in `ask` or
   a separate human-review hold.
