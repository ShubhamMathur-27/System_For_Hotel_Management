"""About 40 demo guests (no login). Safe to run again: a phone that exists is skipped."""
import sqlite3

from app.repositories import guest_repository
from app.utils import clock

DEMO_NAMES = [
    "Aarav Sharma", "Vivaan Gupta", "Aditya Verma", "Arjun Singh", "Sai Reddy",
    "Krishna Iyer", "Ishaan Mehta", "Rohan Das", "Kabir Khan", "Dev Patel",
    "Ananya Nair", "Diya Joshi", "Saanvi Rao", "Aadhya Menon", "Myra Kapoor",
    "Pari Bose", "Riya Chatterjee", "Kiara Malhotra", "Navya Pillai", "Ira Banerjee",
    "Rahul Yadav", "Amit Tiwari", "Suresh Naidu", "Vikram Chauhan", "Manoj Pandey",
    "Deepak Mishra", "Sanjay Kulkarni", "Nitin Deshmukh", "Harsh Jain", "Karan Saxena",
    "Priya Agarwal", "Neha Bhatt", "Pooja Sinha", "Sneha Ghosh", "Meera Shah",
    "Kavya Hegde", "Tanvi Desai", "Lakshmi Subramanian", "Zoya Siddiqui", "Simran Kaur",
]


def seed(conn: sqlite3.Connection) -> None:
    """Add the demo guests that do not exist yet. Phones are 9000010001, 9000010002, ..."""
    now = clock.now_text()
    for number, name in enumerate(DEMO_NAMES, start=1):
        phone = f"90000{10000 + number}"
        if guest_repository.find_by_phone(conn, phone) is None:
            email = name.lower().replace(" ", ".") + "@example.com"
            guest_repository.add_guest(conn, name, phone, email, now)
