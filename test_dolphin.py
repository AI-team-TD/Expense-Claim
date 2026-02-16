# Replace test_dolphin.py with this:
from transformers import Qwen2VLForConditionalGeneration, AutoProcessor
from PIL import Image
import torch

print("Loading Dolphin (Qwen2.5-VL)...")
model = Qwen2VLForConditionalGeneration.from_pretrained(
    "ByteDance/Dolphin-v2",
    torch_dtype=torch.float16,
    device_map="auto"
)
processor = AutoProcessor.from_pretrained("ByteDance/Dolphin-v2")

# Test receipt
image = Image.open("/home/transdata/Documents/ML/expense-system/receiptB.png")
messages = [{
    "role": "user",
    "content": [
        {"type": "image", "image": image},
        {"type": "text", "text": "Extract all text from this receipt: merchant, date, amount, items"}
    ]
}]

text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
inputs = processor(text=[text], images=[image], return_tensors="pt").to(model.device)

outputs = model.generate(**inputs, max_new_tokens=512)
result = processor.decode(outputs[0], skip_special_tokens=True)
print("\n=== EXTRACTED ===\n", result)