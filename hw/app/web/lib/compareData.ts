export const COMPARE_DATA = {
  "problem": "ข้อ 02 · VoiceOfCustomer (Track B)",
  "subtitle": "เปรียบเทียบ Base Qwen3-4B-Instruct-2507 (ก่อนเทรน) กับ LoRA ที่เทรนแล้ว · ยิงผ่าน NGINX บน GPU",
  "gpu": "Modal 2× NVIDIA A10G (torchrun DDP) · 2 epochs · 8,768 แถว (1889 วินาที)",
  "eval_set": "Validation 800 ข้อความ (seed จาก nonce) · pos=140 · neu=414 · neg=228 · q=18",
  "metrics": [
    {
      "name": "Macro-F1 (Validation 800)",
      "before": 0.488,
      "after": 0.63,
      "unit": "",
      "max": 1.0,
      "target": "≥ 0.450 และดีกว่า Baseline ≥ 0.030",
      "pass": true
    },
    {
      "name": "Accuracy",
      "before": 55.5,
      "after": 72.4,
      "unit": "%",
      "max": 100,
      "target": "สูงกว่าดี",
      "pass": true
    },
    {
      "name": "Recall neg",
      "before": 0.728,
      "after": 0.789,
      "unit": "",
      "max": 1.0,
      "target": "สูงกว่าดี",
      "pass": true
    },
    {
      "name": "F1 คลาส q (คำถาม)",
      "before": 0.28,
      "after": 0.476,
      "unit": "",
      "max": 1.0,
      "target": "สูงกว่าดี",
      "pass": true
    }
  ],
  "samples": [
    {
      "id": "42",
      "input": "#รีวิวรถยนต์ใหม่ Chevrolet Trailblazer 2.5L VGT LTZ Z71 4x4 AT . รถอเนกประสงค์ 7 ที่นั่ง ระดับพรีเมียม เหมาะสำหรับที่จะเป็นรถครอบครัว ด้วยดีไซน์ผสมผสานเสน่ห์สไตล์รถอเมริกันพันธุ์แกร่งไว้อย่างลงตัว ในร",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 219.0,
      "after_ms": 309.0
    },
    {
      "id": "49",
      "input": "นาวาร่าวิ่งไหมครับ",
      "truth": "neu",
      "before": "q",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 183.0,
      "after_ms": 273.0
    },
    {
      "id": "54",
      "input": "กลับมาเลี้ยงๆ",
      "truth": "pos",
      "before": "neu",
      "after": "pos",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 230.0,
      "after_ms": 260.0
    },
    {
      "id": "60",
      "input": "กิจกรรมดี เพื่อสุขภาพ พร้อมเสื้อสวยๆ เสื้อปั่นจักรยาน ลายเสื้อเป็นฝีมือรักกิจที่ออกแบบ สวยมั้ยคะ สนใจติดต่อไปตามรูปคะ #ubeer",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 213.0,
      "after_ms": 286.0
    },
    {
      "id": "66",
      "input": "#ฮอนด้าที่รัก #EnjoyHondaThailand เลือกรถยนต์ฮอนด้าที่รัก มา 1 รุ่น และบอกเหตุผล คือ Honda Civic hatchback turbo เพราะเครื่องแรง ทนทาน ประหยัดน้ำมัน ใช้แล้วมั่นใจในความปลอดภัย โดยเฉพาะเมื่อขับออกต่างจ",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 215.0,
      "after_ms": 314.0
    },
    {
      "id": "85",
      "input": "ยังมีเบียร์ช้างรวมในบุฟเฟต์อยู่อีกไหมครับ เมื่อก่อนไปบ่อย ปล. กลับมาอยู่ไทยได้ปีกว่าละครับ",
      "truth": "neu",
      "before": "q",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 212.0,
      "after_ms": 266.0
    },
    {
      "id": "89",
      "input": "เเม่นมากก555",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 191.0,
      "after_ms": 289.0
    },
    {
      "id": "105",
      "input": "คุณลูกค้าสามารถรับชมรายการอาหารและราคาได้ที่เว็บไซต์ในหมวด เดลิเวอรี่ ได้เลยนะคะ https://www.mkrestaurant.com/th/delivery",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 198.0,
      "after_ms": 260.0
    },
    {
      "id": "0",
      "input": "วันที่6/3/61 เสียอารมณ์มาเร้ย. อาหารช้ามากกกกก นั่งคอย ประมาน20 นาที พนักงานยกน้ำจิ้มมาโดยไม่ใช้ถาด เอาถ้วยซ้อนๆกันออกมา จนเช็คบิล ตับหวานก้อไม่ได้",
      "truth": "neg",
      "before": "neg",
      "after": "neg",
      "before_ok": true,
      "after_ok": true,
      "before_ms": 208.0,
      "after_ms": 260.0
    },
    {
      "id": "572",
      "input": "รอก่อนครับกำลังไป",
      "truth": "neu",
      "before": "neu",
      "after": "neu",
      "before_ok": true,
      "after_ok": true,
      "before_ms": 257.0,
      "after_ms": 266.0
    },
    {
      "id": "1202",
      "input": "เหมือนแม่อะภามนี่กิน285หรอ เห้อ กุเส้า แดกเหล้าขาวแม่ง",
      "truth": "neg",
      "before": "neg",
      "after": "neg",
      "before_ok": true,
      "after_ok": true,
      "before_ms": 194.0,
      "after_ms": 238.0
    },
    {
      "id": "1821",
      "input": "ร้านข้างibisกะตะไม่มีรูปเบียร์สิงห์และไม่มีร้านนี้",
      "truth": "neu",
      "before": "neg",
      "after": "neg",
      "before_ok": false,
      "after_ok": false,
      "before_ms": 188.0,
      "after_ms": 243.0
    }
  ]
};
