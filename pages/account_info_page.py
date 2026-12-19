"""/signup – 'Enter Account Information' form, then the 'Account Created!' screen."""
from pages.base_page import BasePage
from utils.data_factory import User


class AccountInfoPage(BasePage):
    PATH = "/signup"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.heading = page.get_by_text("Enter Account Information")
        self.title_mr = page.locator("#id_gender1")
        self.title_mrs = page.locator("#id_gender2")
        self.password = page.locator("[data-qa='password']")
        self.days = page.locator("[data-qa='days']")
        self.months = page.locator("[data-qa='months']")
        self.years = page.locator("[data-qa='years']")
        self.first_name = page.locator("[data-qa='first_name']")
        self.last_name = page.locator("[data-qa='last_name']")
        self.company = page.locator("[data-qa='company']")
        self.address1 = page.locator("[data-qa='address']")
        self.address2 = page.locator("[data-qa='address2']")
        self.country = page.locator("[data-qa='country']")
        self.state = page.locator("[data-qa='state']")
        self.city = page.locator("[data-qa='city']")
        self.zipcode = page.locator("[data-qa='zipcode']")
        self.mobile = page.locator("[data-qa='mobile_number']")
        self.create_account_button = page.locator("[data-qa='create-account']")
        # 'Account Created!' screen
        self.account_created = page.locator("[data-qa='account-created']")
        self.continue_button = page.locator("[data-qa='continue-button']")

    def fill_account_details(self, user: User) -> None:
        self.click(self.title_mr if user.title == "Mr" else self.title_mrs, f"Title {user.title}")
        self.fill(self.password, user.password, "Password", secret=True)
        self.select(self.days, user.birth_date, "Birth day")
        self.select(self.months, user.birth_month, "Birth month")
        self.select(self.years, user.birth_year, "Birth year")
        self.fill(self.first_name, user.first_name, "First name")
        self.fill(self.last_name, user.last_name, "Last name")
        self.fill(self.company, user.company, "Company")
        self.fill(self.address1, user.address1, "Address 1")
        self.fill(self.address2, user.address2, "Address 2")
        self.select(self.country, user.country, "Country")
        self.fill(self.state, user.state, "State")
        self.fill(self.city, user.city, "City")
        self.fill(self.zipcode, user.zipcode, "Zipcode")
        self.fill(self.mobile, user.mobile_number, "Mobile number")

    def create_account(self) -> None:
        self.submit(self.create_account_button, "Create Account")

    def continue_after_creation(self) -> None:
        self.submit(self.continue_button, "Continue", retry_get=True)  # a plain link (GET /)
