import sys
from voice import Voice

def main():
    print("Initializing Voice...")
    voice = Voice()
    print("Calling voice.speak...")
    voice.speak("This is a test of the text to speech engine.")
    print("Done testing.")

if __name__ == "__main__":
    main()
