import requests
import json
import os
import time

# Configuration
API_URL = "http://localhost:8001/api/v1/chat"
headers = {"Content-Type": "application/json"}

def print_agent_msg(text):
    print(f"\n🤖 Agent: {text}")

def play_audio(file_path):
    if not file_path or not os.path.exists(file_path):
        return
    
    print("   (🔊 Speaking...)")
    if os.name == 'nt':
        os.startfile(file_path)
    else:
        # Fallback/Other OS
        pass

def main():
    print("="*50)
    print("   TASKFLOW AGENT - VOICE CHAT")
    print("="*50)
    print("Typing 'exit' to quit.\n")

    while True:
        user_input = input("👤 You: ").strip()
        if user_input.lower() in ['exit', 'quit']:
            break
        
        if not user_input:
            continue

        try:
            payload = {
                "message": user_input,
                "voice_enabled": True,  # FORCE VOICE
                "voice_speed": 1.0,
                "voice_quality": 32
            }
            
            # Send to Backend
            response = requests.post(API_URL, json=payload)
            
            if response.status_code == 200:
                data = response.json()
                agent_text = data.get("text", "")
                audio_url = data.get("audio_url")
                
                print_agent_msg(agent_text)
                
                if audio_url:
                    play_audio(audio_url)
                else:
                    print("   (❌ No audio returned)")
            else:
                print(f"❌ Server Error: {response.status_code}")
                print(response.text)

        except requests.exceptions.ConnectionError:
            print("❌ Error: Could not connect to Agent Backend (is it running on port 8080?)")
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    main()
