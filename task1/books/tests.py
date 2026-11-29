from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework import status
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from users.models import User
from books.models import Book, BorrowRequest


class BookTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        self.admin = User.objects.create_user(
            phone="07111111111",
            first_name="Admin",
            last_name="User",
            password="Test123456!",
            role="administration",
        )

        self.client.force_authenticate(user=self.admin)

        self.book = Book.objects.create(
            title="Harry Potter",
            author_name="J.K. Rowling",
            isbn="1234567890123",
            description="A fantasy novel",
            genre="Fantasy",
            total_copies=5,
            available_copies=5,
            status=Book.Status.APPROVED,
        )

        self.client_user = User.objects.create_user(
            phone="07000000002",
            first_name="Client",
            last_name="Test",
            password="Test12345!",
            role="client",
        )

        self.author = User.objects.create_user(
            phone="07000000003",
            first_name="Author",
            last_name="Test",
            password="Test12345!",
            role="author",
        )

    # Test 1: List all books
    def test_list_books(self):
        url = reverse("book-list")

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "Harry Potter")

    # Test 2: Get a specific book
    def test_get_book_detail(self):
        url = reverse("book-detail", kwargs={"pk": self.book.pk})

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Harry Potter")

    # Test 3: Add a book
    def test_add_book(self):
        url = reverse("book-list")

        data = {
            "title": "The Hobbit",
            "author_name": "J.R.R. Tolkien",
            "isbn": "1234567890124",
            "description": "A fantasy adventure",
            "genre": "Fantasy",
            "total_copies": 4,
            "available_copies": 4,
        }

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Book.objects.count(), 2)
        self.assertEqual(response.data["book"]["title"], "The Hobbit")

    # Test 4: Update a book
    def test_update_book(self):
        url = reverse("book-detail", kwargs={"pk": self.book.pk})

        data = {
            "title": "Harry Potter 2",
        }

        response = self.client.patch(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["book"]["title"],
            "Harry Potter 2",
        )

        self.book.refresh_from_db()
        self.assertEqual(self.book.title, "Harry Potter 2")

    # Test 5: Delete a book
    def test_delete_book(self):
        url = reverse("book-detail", kwargs={"pk": self.book.pk})

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Book.objects.filter(pk=self.book.pk).exists()
        )

    # Test 6: Approve book
    def test_approve_book(self):
        url = reverse("book-approve", args=[self.book.id])
        response = self.client.post(url)

        self.book.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.book.status, Book.Status.APPROVED)

    # Test 7: Reject book
    def test_reject_book(self):
        url = reverse("book-reject", args=[self.book.id])
        response = self.client.post(url)

        self.book.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.book.status, Book.Status.REJECTED)


    # Test 8: Requesting to borrow a book
    def test_book_borrow(self):
        url = reverse("book-borrow", args=[self.book.pk])

        users = [self.client_user, self.author, self.admin]

        for user in users:
            self.client.force_authenticate(user=user)

            response = self.client.post(url)

            self.assertEqual(
                response.status_code,
                status.HTTP_201_CREATED,
            )

        # Check that all three requests were created
        self.assertEqual(
            BorrowRequest.objects.filter(
                book=self.book,
                status=BorrowRequest.Status.PENDING,
            ).count(),
            3,
        )

    # Test 9: Approving a borrow request
    def test_borrow_approve(self):
        borrow = BorrowRequest.objects.create(
            book=self.book,
            user=self.client_user,
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse("borrow-approve", args=[borrow.pk])
        response = self.client.post(url)

        borrow.refresh_from_db()
        self.book.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            borrow.status,
            BorrowRequest.Status.BORROWED,
        )

        self.assertIsNotNone(borrow.borrowed_at)
        self.assertIsNotNone(borrow.due_date)

        # Available copies should decrease from 5 to 4
        self.assertEqual(self.book.available_copies, 4)

    # Test 10: Rejecting a borrow request
    def test_borrow_reject(self):
        borrow = BorrowRequest.objects.create(
            book=self.book,
            user=self.client_user,
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse("borrow-reject", args=[borrow.pk])
        response = self.client.post(url)

        borrow.refresh_from_db()
        self.book.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            borrow.status,
            BorrowRequest.Status.REJECTED,
        )

        # Available copies should remain at 5
        self.assertEqual(self.book.available_copies, 5)

    # Test 11: Returning a borrowed book
    def test_borrow_return(self):
        # Reduce available stock to simulate an existing borrowing
        self.book.available_copies = 2
        self.book.save()

        borrow = BorrowRequest.objects.create(
            book=self.book,
            user=self.client_user,
            status=BorrowRequest.Status.BORROWED,
            borrowed_at=timezone.now(),
            due_date=timezone.now().date() + timedelta(days=14),
        )

        self.client.force_authenticate(user=self.admin)

        url = reverse("borrow-return", args=[borrow.pk])
        response = self.client.post(url)

        borrow.refresh_from_db()
        self.book.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            borrow.status,
            BorrowRequest.Status.RETURNED,
        )

        self.assertIsNotNone(borrow.returned_at)

        # Available copies should increase from 2 to 3
        self.assertEqual(self.book.available_copies, 3)