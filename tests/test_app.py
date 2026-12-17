import tempfile
import unittest
from pathlib import Path

from routes import create_app


class LocalAppTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = create_app(Path(self.directory.name))
        self.client = self.app.test_client()

    def post(self, path, **fields):
        self.client.get("/")
        with self.client.session_transaction() as saved:
            fields["csrf_token"] = saved["csrf_token"]
        return self.client.post(path, data=fields)

    def test_listing_data_and_unknown_detail(self):
        listings = self.client.get("/load_data").get_json()["condos"]
        self.assertEqual(len(listings), 60)
        self.assertEqual(len({item["mlsnum"] for item in listings}), 60)
        self.assertEqual(self.client.get(f"/info/{listings[0]['mlsnum']}").status_code, 200)
        self.assertEqual(self.client.get("/info/0").status_code, 404)

    def test_favorite_survives_restart_and_is_private(self):
        self.post("/signup", username="reader", password="local-test-password", password2="local-test-password")
        self.post("/login", username="reader", password="local-test-password")
        listing = self.client.get("/load_data").get_json()["condos"][0]["mlsnum"]
        self.post(f"/like/{listing}")
        self.post(f"/like/{listing}")
        restarted = create_app(Path(self.directory.name)).test_client()
        restarted.set_cookie("session", self.client.get_cookie("session").value)
        self.assertIn(f"/info/{listing}", restarted.get("/profile/reader").get_data(as_text=True))
        self.assertEqual(restarted.get("/profile/another-user").status_code, 403)
        self.post(f"/unlike_prof/{listing}")
        self.assertNotIn(f"/info/{listing}", self.client.get("/profile/reader").get_data(as_text=True))
        self.assertEqual(self.client.get(f"/unlike_prof/{listing}").status_code, 405)

    def test_invalid_form_and_missing_csrf(self):
        self.assertEqual(self.client.post("/signup", data={}).status_code, 400)
        self.assertEqual(self.post("/predict", sqft="nan").status_code, 400)
