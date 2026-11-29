from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from .models import Book, BorrowRequest
from .serializers import BookSerializer, BorrowRequestSerializer

BORROW_DAYS = 14

# Gets role
def get_role(user):
    return getattr(user, "role", None)

# Get approved bookss
def visible_books(user):
    # Admin can see all books
    if get_role(user) == "administration":
        return Book.objects.all()
    return Book.objects.filter(status=Book.Status.APPROVED)

# Response for non admin users
def admin_only_response():
    return Response(
        {"detail": "Only administration users can perform this action."},
        status=status.HTTP_403_FORBIDDEN,
    )

# Shared by approve and reject: admin sets a book's status
def set_book_status(request, pk, new_status):
    if get_role(request.user) != "administration":
        return admin_only_response()

    book = get_object_or_404(Book, pk=pk)
    book.status = new_status
    book.save(update_fields=["status"])
    return Response(BookSerializer(book).data)

# Bad request message
def bad_request(message):
    return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST)

# ---------------------------- Books ----------------------------

# List all books and add books
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def book_list(request):
    # GET: List all books
    if request.method == "GET":
        books = visible_books(request.user)
        serializer = BookSerializer(books, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # POST: Add book (admin: direct, author: needs approval)
    role = get_role(request.user)
    if role not in ("administration", "author"):
        return Response(
            {"detail": "Only administration and author users can add books"},
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = BookSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    if role == "administration":
        # Admin books are published directly
        book = serializer.save(status=Book.Status.APPROVED)
    else:
        # Author books wait for admin approval
        book = serializer.save(status=Book.Status.PENDING, author=request.user)

    return Response(
        {
            "message": "Book added successfully",
            "book": BookSerializer(book).data,
        },
        status=status.HTTP_201_CREATED,
    )

# Get, update and delete specific books
@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def book_detail(request, pk):
    # GET: display selected book data
    book = get_object_or_404(visible_books(request.user), pk=pk)

    if request.method == "GET":
        serializer = BookSerializer(book)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # PUT/PATCH: Update book
    if get_role(request.user) != "administration":
        return Response(
            {"detail": "Only administration users can modify books"},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method in ["PUT", "PATCH"]:
        serializer = BookSerializer(
            book,
            data=request.data,
            partial=(request.method == "PATCH"),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "message": "Book updated successfully",
                "book": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    # DELETE: Delete book
    book.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)

# Approves authors book
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def book_approve(request, pk):
    return set_book_status(request, pk, Book.Status.APPROVED)

# Reject an authors book
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def book_reject(request, pk):
    return set_book_status(request, pk, Book.Status.REJECTED)

# --------------------------- Borrowing ---------------------------

# Review borrow requests (admin only)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def borrow_list(request):
    if get_role(request.user) != "administration":
        return admin_only_response()

    borrows = BorrowRequest.objects.order_by("-created_at")
    status_filter = request.query_params.get("status")
    if status_filter:
        borrows = borrows.filter(status=status_filter)
    return Response(BorrowRequestSerializer(borrows, many=True).data)

# Request to borrow a book (all roles)
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def book_borrow(request, pk):
    # Only approved books can be borrowed
    book = get_object_or_404(Book, pk=pk, status=Book.Status.APPROVED)

    if book.available_copies < 1:
        return bad_request("No copies available.")

    # Block duplicate active requests for the same book
    already_active = BorrowRequest.objects.filter(
        book=book,
        user=request.user,
        status__in=[BorrowRequest.Status.PENDING, BorrowRequest.Status.BORROWED],
    ).exists()
    if already_active:
        return bad_request("You already have an active request for this book.")

    borrow = BorrowRequest.objects.create(book=book, user=request.user)
    return Response(
        BorrowRequestSerializer(borrow).data, status=status.HTTP_201_CREATED
    )

# Accept a pending request: BORROWED
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def borrow_approve(request, pk):
    if get_role(request.user) != "administration":
        return admin_only_response()

    with transaction.atomic():
        borrow = get_object_or_404(BorrowRequest.objects.select_for_update(), pk=pk)
        if borrow.status != BorrowRequest.Status.PENDING:
            return bad_request("Only pending requests can be approved.")

        book = Book.objects.select_for_update().get(pk=borrow.book_id)
        if book.available_copies < 1:
            return bad_request("No copies available.")

        book.available_copies -= 1
        book.save(update_fields=["available_copies"])

        now = timezone.now()
        borrow.status = BorrowRequest.Status.BORROWED
        borrow.borrowed_at = now
        borrow.due_date = (now + timedelta(days=BORROW_DAYS)).date()
        borrow.save(update_fields=["status", "borrowed_at", "due_date"])

    return Response(BorrowRequestSerializer(borrow).data)

# Reject a pending request
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def borrow_reject(request, pk):
    if get_role(request.user) != "administration":
        return admin_only_response()

    borrow = get_object_or_404(BorrowRequest, pk=pk)
    if borrow.status != BorrowRequest.Status.PENDING:
        return bad_request("Only pending requests can be rejected.")

    borrow.status = BorrowRequest.Status.REJECTED
    borrow.save(update_fields=["status"])
    return Response(BorrowRequestSerializer(borrow).data)

# Return a book: RETURNED
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def borrow_return(request, pk):
    if get_role(request.user) != "administration":
        return admin_only_response()

    with transaction.atomic():
        borrow = get_object_or_404(BorrowRequest.objects.select_for_update(), pk=pk)
        if borrow.status != BorrowRequest.Status.BORROWED:
            return bad_request("Only borrowed books can be returned.")

        book = Book.objects.select_for_update().get(pk=borrow.book_id)
        book.available_copies += 1
        book.save(update_fields=["available_copies"])

        borrow.status = BorrowRequest.Status.RETURNED
        borrow.returned_at = timezone.now()
        borrow.save(update_fields=["status", "returned_at"])

    return Response(BorrowRequestSerializer(borrow).data)