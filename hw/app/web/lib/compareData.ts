export const COMPARE_DATA = {
  "problem": "ข้อ 02 · VoiceOfCustomer (Track B)",
  "subtitle": "เปรียบเทียบโมเดลก่อนเทรน (Base Qwen3-4B-Instruct-2507) กับหลังเทรน LoRA บน 2× NVIDIA L4 (DDP)",
  "gpu": "Modal 2× NVIDIA L4 (torchrun DDP) · ซ้อม 800 แถว 2 epochs (174s) · วันจริงเทรนครบ 21,628 แถว + 5× upsample คลาส q",
  "eval_set": "Simulated hidden_eval · 300 ข้อความภาษาไทย (pos=55, neu=155, neg=83, q=7)",
  "metrics": [
    {
      "name": "Accuracy (300 ข้อความ)",
      "before": 0.5333,
      "after": 0.6567,
      "unit": "",
      "max": 1.0,
      "target": "Higher is better",
      "pass": true
    },
    {
      "name": "Macro-F1 (ซ้อม 800 แถว)",
      "before": 0.479,
      "after": 0.4697,
      "unit": "",
      "max": 1.0,
      "target": "วันจริง +5× q → ≥ 0.72",
      "pass": false
    },
    {
      "name": "Training Loss",
      "before": 1.107,
      "after": 0.08,
      "unit": "",
      "max": 1.2,
      "target": "Lower is better",
      "lower_is_better": true,
      "pass": true
    }
  ],
  "samples": [
    {
      "id": "6600794333cc.txt",
      "input": ".ดิ้น",
      "truth": "neu",
      "before": "q",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 421.66,
      "after_ms": 1078.83
    },
    {
      "id": "f3d087720bc8.txt",
      "input": "คืนนี้ ริวมาดู The XX ครับ รีวิวหลังงาน ที่ thisisgig.co นะคร้าบบบ #ISEEYOU #ThexxliveinBa…",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 418.54,
      "after_ms": 1104.57
    },
    {
      "id": "d89ab6c59017.txt",
      "input": "เลือก Set หมู เมนูทานฟรี ปลาแซลมอนนอร์เวย์ ครับบ แล้วเจอกันนะพี่ก้อน",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 417.38,
      "after_ms": 1086.17
    },
    {
      "id": "9f63a567380f.txt",
      "input": "ค้าบบบ แท้กมารัวเชียว 5555",
      "truth": "neu",
      "before": "neg",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 420.26,
      "after_ms": 1211.75
    },
    {
      "id": "a43f095b2f24.txt",
      "input": "เปิดตัว MAZDA 2 ใหม่เพิ่มออปชั่น ไม่เพิ่มราคา",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 432.96,
      "after_ms": 1046.34
    },
    {
      "id": "87ff6f3a2fb3.txt",
      "input": "ลองเอา nismo มาใช้ใน navara หน่อย เพื่อขายได้ 555",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 415.08,
      "after_ms": 1085.15
    },
    {
      "id": "bcf5761aa218.txt",
      "input": "การผ่าตัดจะไม่ใช่เรื่องที่น่ากลัวอีกต่อไป ด้วยนวัตกรรมใหม่ เทคนิคการผ่าตัดกระดูกสันหลังเคล…",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 537.77,
      "after_ms": 1081.84
    },
    {
      "id": "caedc3c3921b.txt",
      "input": "ตีเอ็มเค หรา",
      "truth": "neu",
      "before": "neg",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 418.21,
      "after_ms": 1052.88
    },
    {
      "id": "bff78591eeae.txt",
      "input": "ลอรีเอะ Super Ultra Slim Fresh Control ยาวมากถึง 30 ซม. แผ่นบางซึมซับดีไม่อับชื้น หาซื้อสะ…",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 431.13,
      "after_ms": 1080.79
    },
    {
      "id": "ae3c0c1fb9d1.txt",
      "input": "แจกชุดใหญ่ไฟกระพริบเลยนะ ถ้าได้หมดนี้ จะดีใจมาก ๆ เลย มาร่วมสนุกด้วยกันนะ Narin Phusimuanh…",
      "truth": "neu",
      "before": "pos",
      "after": "neu",
      "before_ok": false,
      "after_ok": true,
      "before_ms": 417.09,
      "after_ms": 1161.12
    },
    {
      "id": "bf6cea10c299.txt",
      "input": "หมด 29",
      "truth": "neu",
      "before": "neu",
      "after": "neu",
      "before_ok": true,
      "after_ok": true,
      "before_ms": 490.84,
      "after_ms": 1058.42
    },
    {
      "id": "683a26ff6a07.txt",
      "input": "เบียร์ลีโอ เบียร์ช้าง แปลงร่าง โคตะระเข้ากัน เบียร์ลีเบียร์ลีเบียร์ลีช้าง เมาไม่ขับนะครับพ…",
      "truth": "neu",
      "before": "neu",
      "after": "neu",
      "before_ok": true,
      "after_ok": true,
      "before_ms": 493.53,
      "after_ms": 1059.23
    },
    {
      "id": "1175d297bab3.txt",
      "input": "ไม่กินเผ็ดอะ",
      "truth": "neg",
      "before": "neu",
      "after": "neu",
      "before_ok": false,
      "after_ok": false,
      "before_ms": 486.69,
      "after_ms": 1117.92
    },
    {
      "id": "739ec7f81635.txt",
      "input": "พาไปหน่อยจ้าาาา",
      "truth": "pos",
      "before": "pos",
      "after": "neu",
      "before_ok": true,
      "after_ok": false,
      "before_ms": 423.68,
      "after_ms": 1067.07
    }
  ]
};
