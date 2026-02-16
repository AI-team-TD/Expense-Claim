import torch
from transformers import Qwen2_5_VLForConditionalGeneration, AutoProcessor
from qwen_vl_utils import process_vision_info
from PIL import Image

# 1. Setup Model ID
model_id = "ByteDance/Dolphin-v2"

print(f"Loading Dolphin-v2 to RTX 4060...")

# 2. Correct Loading Logic for 8GB VRAM
model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
    model_id,
    torch_dtype=torch.float16, 
    device_map="cuda",         
    trust_remote_code=True
)
processor = AutoProcessor.from_pretrained(model_id, trust_remote_code=True)

print("Success: Dolphin-v2 is ready on GPU!")

def perform_ocr(image_path: str):
    """
    Takes a path to an image and returns structured Markdown text.
    """
    # 3. Refined Prompt: Explicitly asks for TRANSCRIPTION instead of DETECTION
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "image", "image": image_path},
                {
                    "type": "text", 
                    "text": "SYSTEM: You are a high-accuracy OCR engine. "
                            "TASK: Transcribe every word and number from this image. "
                            "FORMAT: Output the result as a Markdown table. "
                            "RESTRICTION: Do not provide coordinates, bounding boxes, or location metadata. "
                            "Only provide the visible text."
                }
            ],
        }
    ]

    # 4. Preprocess inputs
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    image_inputs, video_inputs = process_vision_info(messages)
    
    inputs = processor(
        text=[text],
        images=image_inputs,
        videos=video_inputs,
        padding=True,
        return_tensors="pt",
    ).to("cuda")

    # 5. Generate output - Force accuracy with temperature=0
    with torch.no_grad():
        generated_ids = model.generate(
            **inputs, 
            max_new_tokens=2048,
            do_sample=False,
            temperature=0.0  # Crucial for factual receipt data
        )
    
    # 6. Trim and decode the output
    generated_ids_trimmed = [
        out_ids[len(in_ids) :] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
    ]
    output_text = processor.batch_decode(
        generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
    )
    
    return output_text[0]