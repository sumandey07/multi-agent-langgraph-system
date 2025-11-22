from langchain.tools import tool


@tool("get_weather_data")
def get_weather_data(city: str):
    """
    Returns dummy weather data for a city.
    """
    weather_data = {
        "paris": {"temp": "18 °C", "condition": "Cloudy", "humidity": "60%"},
        "london": {"temp": "15 °C", "condition": "Rainy", "humidity": "75%"},
        "tokyo": {"temp": "22 °C", "condition": "Sunny", "humidity": "50%"},
        "delhi": {"temp": "28 °C", "condition": "Hot", "humidity": "40%"},
    }

    if not city:
        return "No city provided."

    city = city.strip().lower()

    return weather_data.get(
        city,
        {"temp": "Not Available", "condition": "Unknown", "humidity": "Not Available"},
    )
