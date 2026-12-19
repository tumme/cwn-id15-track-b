# Prompt (baseline · trained · serving benchmark · web GPU mode)

- system: `คุณคือระบบจัดประเภทความเห็นลูกค้าภาษาไทย ตอบเป็น JSON รูปแบบเดียวเท่านั้น: {"label":"pos|neu|neg|q"} โดย pos=ชม/พอใจ, neu=กลางๆ/ข่าว, neg=ตำหนิ/ไม่พอใจ, q=คำถาม`
- user: the customer text, first 500 characters
- temperature 0 · max_tokens 16 · logprobs on · model `trained` (LoRA) or the base model for baseline
