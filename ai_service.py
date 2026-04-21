import base64
from openai import AsyncOpenAI
import config
from google import genai
from prompt import SYSTEM_PROMPT

# Initialize OpenAI client
openai_client = AsyncOpenAI(api_key=config.OPENAI_API_KEY)

# Initialize Gemini client for Image Generation
gemini_client = genai.Client(api_key=config.GEMINI_API_KEY)

async def ask_gpt(messages_history):
    """
    Sends conversational history to OpenAI and returns the string response.
    messages_history is expected to be a list of dicts: [{"role": "user", "content": "..."}, ...]
    """
    # Ensure system prompt is first
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages_history
    
    try:
        response = await openai_client.chat.completions.create(
            model=config.OPENAI_MODEL,
            messages=messages,
            temperature=0.7
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"Error calling OpenAI: {e}")
        return "К сожалению, произошла ошибка на стороне ИИ-модели. Пожалуйста, попробуй еще раз позже."

def generate_image_gemini(prompt):
    """
    Calls Gemini API (Nano Banana) to generate an image based on the English prompt.
    Returns the image bytes or None on failure.
    """
    try:
        response = gemini_client.models.generate_content(
            model='gemini-3.1-flash-image-preview',
            contents=[prompt],
        )
        
        # Extract the image bytes
        if hasattr(response, 'parts'):
            for part in response.parts:
                if part.inline_data is not None:
                    # In python SDK part.inline_data.data usually holds the raw bytes
                    return part.inline_data.data
        elif hasattr(response.candidates[0].content, 'parts'):
             for part in response.candidates[0].content.parts:
                  if part.inline_data:
                       return part.inline_data.data

        # Fallback if different structure
        for img in response.generated_images:
            return img.image.image_bytes
        return None
    except Exception as e:
        print(f"Error calling Gemini Image Gen (Nano Banana): {e}")
        return None
