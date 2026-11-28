from django.urls import path
from . import views

urlpatterns = [
    # Books
    path("", views.book_list, name="book-list"),
    path("<int:pk>/", views.book_detail, name="book-detail"),
    path("<int:pk>/approve/", views.book_approve, name="book-approve"),
    path("<int:pk>/reject/", views.book_reject, name="book-reject"),
    
    # Borrowing
    path("borrows/", views.borrow_list, name="borrow-list"),
    path("<int:pk>/borrow/", views.book_borrow, name="book-borrow"),
    path("<int:pk>/approve/", views.book_approve, name="book-approve"),
]