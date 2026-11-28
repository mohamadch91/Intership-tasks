from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.core.files.uploadedfile import SimpleUploadedFile

from .models import User

# Create your tests here.
class RegisterTest(APITestCase):
    # Test 1: Register user succes
    def test_register_success(self):
        res = self.client.post(
            reverse("register"),
            {
                "phone": "+442738405827",
                "password": "12345678",
                "first_name": "Adi",
                "last_name": "Marim",
            },
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(phone="+442738405827").exists())

class LoginTest(APITestCase):
    def setUp(self):
        User.objects.create_user(
            phone="+442738405827",
            password="12345678",
            first_name="Adi",
            last_name="Marim",
        )

    # Test 2: User login succes
    def test_login_success(self):
        res = self.client.post(
            reverse("login"),
            {
                "phone": "+442738405827",
                "password": "12345678",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

    # Test 3: wrong password is rejected
    def test_login_wrong_password(self):
        res = self.client.post(
            reverse("login"),
            {
                "phone": "+442738405827",
                "password": "wrongpassword",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

class ProfileTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone="+442738405827",
            password="12345678",
            first_name="Adi",
            last_name="Marim",
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse("profile")

    # Test 4: Logged in user checks profile
    def test_get_profile_success(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.get(reverse("profile"))

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["phone"], "+442738405827")
        self.assertEqual(res.data["first_name"], "Adi")
        self.assertEqual(res.data["last_name"], "Marim")
        self.assertEqual(res.data["role"], "client")
        self.assertIn("photo", res.data)

    # Test 5: Update user profile
    def test_profile_update_success(self):
        res = self.client.put(
            self.url, {"first_name": "Moe", "last_name": "Smith"}, 
            format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Moe")
        self.assertEqual(self.user.last_name, "Smith")

    # Test 6: Delete profile photo
    def test_delete_profile_photo_success(self):
        self.user.photo.save(
            "profile.jpg",
            SimpleUploadedFile(
                "profile.jpg",
                b"test image content",
                content_type="image/jpeg"
            )
        )

        res = self.client.delete(
            reverse("delete-profile-photo")
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        # Check photo and if account still exists
        self.assertTrue(User.objects.filter(id=self.user.id).exists())
        self.assertFalse(self.user.photo)

class AdminProfileTest(APITestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            phone="+441111111111", password="12345678",
            first_name="Cli", last_name="Ent",
        )
        self.other = User.objects.create_user(
            phone="+442222222222", password="12345678",
            first_name="Oth", last_name="Er",
        )
        self.admin = User.objects.create_user(
            phone="+443333333333", password="12345678",
            first_name="Ad", last_name="Min", role="administration",
        )

    # Test 7: Client cannot view another user's profile
    def test_client_cannot_view_other_profile(self):
        self.client.force_authenticate(user=self.client_user)
        res = self.client.get(reverse("profile-detail", kwargs={"pk": self.other.pk}))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    # Test 8: Administration can view any user's profile
    def test_admin_can_view_any_profile(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.get(reverse("profile-detail", kwargs={"pk": self.other.pk}))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["phone"], "+442222222222")

    # Test 9: Administration can update any user's profile
    def test_admin_can_update_any_profile(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.patch(
            reverse("profile-detail", kwargs={"pk": self.other.pk}),
            {"first_name": "Changed"}, format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.other.refresh_from_db()
        self.assertEqual(self.other.first_name, "Changed")