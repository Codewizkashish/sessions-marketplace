from urllib.parse import parse_qs, urlsplit

import responses
from django.test import override_settings

from accounts.models import SocialAccount, User
from core.testing import BaseTest, png

CREDS = {"google": ("gid", "gsecret"), "github": ("hid", "hsecret")}


@override_settings(OAUTH_CREDENTIALS=CREDS)
class OAuthTests(BaseTest):
    def start(self, provider):
        response = self.client.post(f"/api/auth/oauth/{provider}/start/")
        self.assertEqual(response.status_code, 200)
        return parse_qs(urlsplit(response.data["authorize_url"]).query)

    def finish(self, provider, state, code="abc"):
        return self.client.post(
            f"/api/auth/oauth/{provider}/callback/", {"code": code, "state": state}, format="json"
        )

    def mock_google(self, email="new@example.com", verified=True):
        responses.post("https://oauth2.googleapis.com/token", json={"access_token": "t"})
        responses.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            json={"sub": "1", "email": email, "email_verified": verified, "name": "New"},
        )

    @responses.activate
    def test_google_login_issues_working_jwt_and_cookie(self):
        self.mock_google()
        query = self.start("google")
        self.assertEqual(query["redirect_uri"], ["http://localhost:8080/auth/callback/google"])
        response = self.finish("google", query["state"][0])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_new"])
        self.assertEqual(response.data["user"]["role"], "user")
        self.assertTrue(response.cookies["refresh_token"]["httponly"])
        self.assertIn("code_verifier=", responses.calls[0].request.body)
        me = self.client.get("/api/me/", headers={"Authorization": f"Bearer {response.data['access']}"})
        self.assertEqual(me.data["email"], "new@example.com")

    @responses.activate
    def test_second_login_reuses_account(self):
        self.mock_google()
        for expected_new in (True, False):
            response = self.finish("google", self.start("google")["state"][0])
            self.assertEqual(response.data["is_new"], expected_new)
        self.assertEqual(SocialAccount.objects.count(), 1)

    @responses.activate
    def test_github_uses_verified_primary_email_and_links_account(self):
        responses.post("https://github.com/login/oauth/access_token", json={"access_token": "t"})
        responses.get("https://api.github.com/user", json={"id": 9, "login": "x", "name": None})
        responses.get(
            "https://api.github.com/user/emails",
            json=[{"email": "o@example.com", "primary": False, "verified": True},
                  {"email": "User@example.com", "primary": True, "verified": True}],
        )
        response = self.finish("github", self.start("github")["state"][0])
        self.assertEqual(response.data["user"]["id"], self.user.id)
        self.assertFalse(response.data["is_new"])

    @responses.activate
    def test_unverified_email_is_rejected(self):
        self.mock_google(verified=False)
        self.assertEqual(self.finish("google", self.start("google")["state"][0]).status_code, 400)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_wrong_state_or_missing_cookie_is_rejected(self):
        self.assertEqual(self.finish("google", "x").status_code, 400)
        self.start("google")
        self.assertEqual(self.finish("google", "wrong").status_code, 400)

    @responses.activate
    def test_expired_github_code(self):
        responses.post("https://github.com/login/oauth/access_token", json={"error": "bad_code"})
        self.assertEqual(self.finish("github", self.start("github")["state"][0]).status_code, 400)

    @override_settings(OAUTH_CREDENTIALS={"google": ("", ""), "github": ("", "")})
    def test_unconfigured_provider_is_hidden(self):
        self.assertEqual(self.client.get("/api/auth/config/").data["providers"], [])
        self.assertEqual(self.client.post("/api/auth/oauth/google/start/").status_code, 404)


@override_settings(DEMO_LOGIN_ENABLED=True)
class TokenTests(BaseTest):
    def login(self, role="user"):
        return self.client.post("/api/auth/demo/", {"role": role}, format="json")

    def test_refresh_and_logout(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 200)
        stolen = self.client.cookies["refresh_token"].value
        self.assertEqual(self.client.post("/api/auth/logout/").status_code, 204)
        self.client.cookies["refresh_token"] = stolen
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)

    def test_refresh_without_cookie(self):
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)

    def test_disabled_user_cannot_refresh_or_log_in(self):
        self.login()
        User.objects.filter(email="demo.user@example.com").update(is_active=False)
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)
        self.assertEqual(self.login().status_code, 401)

    @override_settings(DEMO_LOGIN_ENABLED=False)
    def test_demo_login_can_be_turned_off(self):
        self.assertEqual(self.login().status_code, 404)

    def test_auth_endpoints_are_rate_limited(self):
        codes = [self.login().status_code for _ in range(21)]
        self.assertEqual(codes[:20], [200] * 20)
        self.assertEqual(codes[20], 429)


class ProfileTests(BaseTest):
    def test_requires_login(self):
        self.assertEqual(self.client.get("/api/me/").status_code, 401)

    def test_update_name_but_not_role_or_email(self):
        data = {"name": "Asha", "role": "creator", "email": "x@example.com"}
        response = self.as_user.patch("/api/me/", data, format="json")
        self.assertEqual(response.data["name"], "Asha")
        self.assertEqual(response.data["role"], "user")
        self.assertEqual(response.data["email"], "user@example.com")

    def test_avatar_is_reencoded_and_resized(self):
        response = self.as_user.patch("/api/me/", {"avatar": png((900, 900))}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.avatar.name.endswith(".webp"))
        self.assertEqual(self.user.avatar.width, 512)

    def test_non_image_is_rejected(self):
        fake = png()
        fake.file.seek(0)
        fake.file.truncate()
        fake.file.write(b"<script>alert(1)</script>")
        response = self.as_user.patch("/api/me/", {"avatar": fake}, format="multipart")
        self.assertEqual(response.status_code, 400)

    def test_become_creator(self):
        self.assertEqual(self.as_user.post("/api/me/become-creator/").data["role"], "creator")
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_creator)
