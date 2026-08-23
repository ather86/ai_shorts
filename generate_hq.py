import torch
from diffusers import DiffusionPipeline, AutoencoderKL, DPMSolverMultistepScheduler, StableDiffusionXLImg2ImgPipeline
from accelerate import Accelerator
import os

# Optimize for high-end NVIDIA GPUs (Ampere, Ada, Blackwell/50-series)
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True

def generate_polished_image(prompt, negative_prompt, output_name="polished_output.png", width=1024, height=1024):
    """
    Generates a high-detail image using SDXL Base + Refiner with hardware optimizations.
    Uses a fixed VAE for better color accuracy and DPM++ 2M Karras scheduler.
    """
    # 1. Initialize Accelerator for mixed precision (fp16)
    accelerator = Accelerator(mixed_precision="fp16")
    device = accelerator.device
    print(f"Using device: {device}")

    # 2. Load a fixed VAE to prevent the 'grayish' look common in SDXL
    vae = AutoencoderKL.from_pretrained(
        "madebyollin/sdxl-vae-fp16-fix", 
        torch_dtype=torch.float16
    )

    # 3. Load the SDXL Base Model
    print("Loading SDXL Base Model...")
    base = DiffusionPipeline.from_pretrained(
        "stabilityai/stable-diffusion-xl-base-1.0",
        vae=vae,
        torch_dtype=torch.float16,
        variant="fp16",
        use_safetensors=True
    )
    
    # Use DPM++ 2M Karras scheduler for a more "polished" look
    base.scheduler = DPMSolverMultistepScheduler.from_config(base.scheduler.config, use_karras_sigmas=True)

    # Enable FreeU for better contrast and detail (SDXL specific settings)
    base.enable_freeu(s1=0.9, s2=0.2, b1=1.2, b2=1.4)

    # 4. Load the SDXL Refiner Model
    # Explicitly use Img2Img pipeline for the refining stage
    print("Loading SDXL Refiner Model...")
    refiner = StableDiffusionXLImg2ImgPipeline.from_pretrained(
        "stabilityai/stable-diffusion-xl-refiner-1.0",
        text_encoder_2=base.text_encoder_2,
        vae=base.vae,
        torch_dtype=torch.float16,
        use_safetensors=True,
        variant="fp16",
    )
    refiner.scheduler = DPMSolverMultistepScheduler.from_config(refiner.scheduler.config, use_karras_sigmas=True)
    
    # Use accelerator to prepare models for device placement and mixed precision
    base, refiner = accelerator.prepare(base, refiner)

    # Leverage high-end GPU memory efficiency on the prepared models
    try:
        base.enable_xformers_memory_efficient_attention()
        refiner.enable_xformers_memory_efficient_attention()
    except Exception:
        print("xformers not available, falling back to attention slicing.")
        base.enable_attention_slicing()
        refiner.enable_attention_slicing()
    # 5. Generation Settings
    n_steps = 50
    high_noise_frac = 0.75
    
    # 6. Execution with Inference Mode for speed and memory efficiency
    with torch.inference_mode():
        print(f"Generating: {prompt[:50]}...")
        
        # Step 1: Base Generation (Outputting Latents)
        latents = base(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=n_steps,
            denoising_end=high_noise_frac,
            width=width,
            height=height,
            num_images_per_prompt=1,
            output_type="latent",
        ).images

        # Step 2: Refiner (Polishing the Latents)
        image = refiner(
            prompt=prompt,
            negative_prompt=negative_prompt,
            num_inference_steps=n_steps,
            denoising_start=high_noise_frac,
            image=latents,
        ).images[0]

    image.save(output_name)
    print(f"Success! Image saved to {os.path.abspath(output_name)}")

if __name__ == "__main__":
    # Example of a high-detail prompt
    hq_prompt = "A hyper-realistic cinematic shot of a mystical forest at dawn, bioluminescent plants, soft bokeh, 8k resolution, highly detailed, polished, masterpiece"
    hq_negative = "blurry, low quality, distorted, grainy, washed out, plastic texture"
    
    generate_polished_image(hq_prompt, hq_negative)