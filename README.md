แบบทดสอบจบการศึกษา Teaching CWN

ชื่อ-นามสกุล: เกียรติบรรจง ชาวน่าน
รหัสพนักงาน: 33562
เลขผู้สอบ: 15
repository นี้: แทร็ก B ข้อ 2 VoiceOfCustomer

แทร็ก A: ข้อ <เลขข้อA> <ชื่อโจทย์A>
github.com/tumme/cwn-id15-track-a

แทร็ก B: ข้อ 2 VoiceOfCustomer
github.com/tumme/cwn-id15-track-b

---

## วิธีเปิดระบบโหมดจำลอง (`AI_MODE=mock`)

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

ตรวจสอบสถานะ: `curl http://127.0.0.1:3430/api/health`

## ข้อมูลแทร็ก B
- กลุ่มโจทย์: ข้อ 2 · 3 · 4 · 5 · 6 · 8 (Qwen3 LoRA/QLoRA + vLLM)
- ป้ายเครื่อง (`STUDENT_TAG`): `hw-15b-<nonce6>`
- Fine-grained token name: `hw-evidence-15b`
