import os
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5000")
SCREENSHOT_DIR = os.getenv("SCREENSHOT_DIR", "reports/screenshots")


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


@pytest.fixture
def driver(request):
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")

    web_driver = webdriver.Chrome(options=options)
    yield web_driver

    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        os.makedirs(SCREENSHOT_DIR, exist_ok=True)
        path = os.path.join(SCREENSHOT_DIR, f"{request.node.name}.png")
        web_driver.save_screenshot(path)
    web_driver.quit()


def test_homepage_loads_catalog(driver):
    driver.get(BASE_URL)
    title = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "page-title"))
    )
    assert "CloudMart Microservices Store" in title.text
    rows = driver.find_elements(By.CSS_SELECTOR, "#catalog-table tbody tr")
    assert len(rows) >= 1


def test_place_order_workflow(driver):
    driver.get(BASE_URL)
    qty_input = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "quantity-input"))
    )
    qty_input.clear()
    qty_input.send_keys("1")
    driver.find_element(By.ID, "submit-order-btn").click()

    banner = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "success-banner"))
    )
    assert "confirmed" in banner.text.lower()

    orders_rows = driver.find_elements(By.CSS_SELECTOR, "#orders-table tbody tr")
    assert len(orders_rows) >= 1


def test_excessive_quantity_shows_error(driver):
    driver.get(BASE_URL)
    qty_input = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "quantity-input"))
    )
    qty_input.clear()
    qty_input.send_keys("999999")
    driver.find_element(By.ID, "submit-order-btn").click()

    err_banner = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "error-banner"))
    )
    assert "insufficient stock" in err_banner.text.lower()
