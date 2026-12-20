# VoiceOfCustomer prompt · Track B · examinee 15

## System prompt

```text
Classify the customer's Thai message into exactly one label: pos, neu, neg, or q. Return only a JSON object with one string field named label, for example {"label":"neu"}. Do not explain.
```

## User message

```text
{{customer_text}}
```

The system prompt above is shared by training, validation, baseline, serving, and the web dispatcher. The user message is the customer's normalized text.
