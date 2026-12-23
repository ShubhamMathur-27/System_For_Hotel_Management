"""Every text shown to the user lives here (see docs/08_MESSAGES_AND_ERRORS.md).
Messages with {name} are filled in with .format(name=value) where they are used."""

# --- App start / general ---
APP_TITLE = "Hotel Booking System"
MISSING_ENV = "Settings file not found. Copy '.env.example' to '.env' and try again."
GOODBYE = "Goodbye."
UNEXPECTED_ERROR = "Something went wrong. Please try again."
DATABASE_PROBLEM = "The database file has a problem and could not be opened."
NOTHING_FOUND = "Nothing found."

# --- Input / validation ---
INVALID_MENU_CHOICE = "Please choose a number from the menu (1-{max})."
EMPTY_INPUT = "This field cannot be empty."
INVALID_NAME = "Name must be 2-60 letters (spaces, . - ' allowed)."
INVALID_PHONE = "Phone must be exactly 10 digits and start with 6, 7, 8 or 9."
INVALID_EMAIL = "Please enter a valid email like name@example.com."
INVALID_USERNAME = "Username must be 4-20 characters: letters, digits or _."
INVALID_PASSWORD = "Password must be 8-64 characters with at least one letter and one digit."
INVALID_DATE = "Enter a real date as YYYY-MM-DD (example 2026-12-25)."
INVALID_TIME = "Enter time as HH:MM (24-hour), example 12:01."
INVALID_NUMBER = "Enter a whole number."
INVALID_NUMBER_RANGE = "Enter a whole number from {min} to {max}."
INVALID_RATING = "Rating must be a whole number from 1 to 5."
INVALID_AMOUNT = "Enter a valid amount in rupees, example 1500 or 1500.50."
INVALID_TEXT = "Text contains characters that are not allowed."
INVALID_YES_NO = "Please type y or n."
TEXT_TOO_LONG = "Text can be at most {max} characters."

INVALID_PASSWORD_MISMATCH = "The two passwords are not the same."

# --- Login / accounts / permission ---
LOGIN_FAILED = "Wrong username or password."
LOGIN_DISABLED = "This account is disabled. Please contact the admin."
LOGIN_TOO_MANY = "Too many wrong attempts. Returning to the main screen."
USERNAME_TAKEN = "This username is already used."
PHONE_ALREADY_REGISTERED = "This phone number already has a login."
PHONE_IN_USE = "A guest with this phone already exists."
OLD_PASSWORD_WRONG = "Old password is not correct."
PASSWORD_SAME = "Choose a new password that is different from the old one."
SIGNUP_DONE = "Account created. You can log in now."
LOGIN_DONE = "Welcome, {name}. You are logged in as {role}."
LOGOUT_DONE = "You are logged out."
PROFILE_UPDATED = "Profile updated."
PASSWORD_CHANGED = "Password changed."
PROFILE_NOT_FOUND = "No guest profile is linked to this account."
NOT_ALLOWED = "You are not allowed to do this."
NOT_YOUR_RECORD = "You can only see your own data."

# --- Settings and first-run data ---
SETTING_UNKNOWN = "Unknown setting: {name}."
SETTING_INVALID = "Value is not allowed for this setting."
SEED_PASSWORD_MISSING = "Set ADMIN_PASSWORD and RECEPTIONIST_PASSWORD in the .env file, then start again."
SEED_USERS_SAME = "ADMIN_USERNAME and RECEPTIONIST_USERNAME must be different."

# --- Hotels and room search (phase 3) ---
CITY_NOT_FOUND = "This city was not found."
HOTEL_NOT_FOUND = "This hotel was not found."
ROOM_TYPE_UNKNOWN = "This hotel has no room type with that name."
PRICE_RANGE_INVALID = "Minimum price cannot be bigger than maximum price."
PRICE_NEGATIVE = "Price cannot be negative."
FLOOR_INVALID = "Floor must be a whole number from 1 to 20."
SORT_INVALID = "Sort must be asc (low to high) or desc (high to low)."
NO_HOTELS_IN_CITY = "This city has no hotels right now."
NO_REVIEWS_YET = "No reviews yet"

# --- Guests (phase 4) ---
GUEST_NOT_FOUND = "This guest was not found."
GUEST_ADDED = "Guest added."
GUEST_UPDATED = "Guest updated."
NOTE_ADDED = "Note added."
NO_NOTES = "No notes for this guest."
NO_STAYS_YET = "No stays yet."
