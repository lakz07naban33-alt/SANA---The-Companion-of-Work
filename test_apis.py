import requests
import config


def test_serper():
    print("\nTesting Serper API...")
    try:
        url = "https://google.serper.dev/search"
        payload = {"q": "weather today"}
        headers = {
            'X-API-KEY': config.SERPER_API_KEY,
            'Content-Type': 'application/json'
        }
        r = requests.post(url, headers=headers, json=payload, timeout=10)
        print(f"Serper Response Status: {r.status_code}")
        if r.status_code != 200:
            print(f"Serper Response Body: {r.text}")
        else:
            print("Serper Success!")
    except Exception as e:
        print(f"Serper Exception: {e}")

def test_weather():
    print("\nTesting Weather API...")
    try:
        url = f"https://api.openweathermap.org/data/2.5/weather?q={config.CITY}&appid={config.WEATHER_API_KEY}&units=metric"
        r = requests.get(url, timeout=10)
        print(f"Weather Response Status: {r.status_code}")
        if r.status_code != 200:
            print(f"Weather Response Body: {r.text}")
        else:
            print("Weather Success!")
    except Exception as e:
        print(f"Weather Exception: {e}")

if __name__ == "__main__":
    test_serper()
    test_weather()
