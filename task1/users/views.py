from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.shortcuts import get_object_or_404

from .models import User
from .serializers import UserSerializer, ProfileSerializer

# Returns the user whose profile is being accessed (any profile if admin)
def get_target_user(request, pk):
    if pk is None or pk == request.user.pk:
        return request.user
    if request.user.role != "administration":
        return None
    return get_object_or_404(User, pk=pk)

# Gets all users
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_list(request):
    if request.user.role != "administration":
        return Response({"detail": "Only administration users can list users."},
                        status=status.HTTP_403_FORBIDDEN)
    return Response(ProfileSerializer(User.objects.all(), many=True).data)

# Creates a new user
@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    serializer = UserSerializer(data=request.data)

    if serializer.is_valid():
        # Create user in database
        user = serializer.save()
        return Response(
            {
                "message": "Registered succesfully",
                "user": UserSerializer(user).data
            },
            status=status.HTTP_201_CREATED
        )

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )

# Ask users for login details
@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    # Get phone and password from user
    phone = request.data.get("phone")
    password = request.data.get("password")
    if not phone or not password:
        return Response(
            {"error": "Phone number and password are both required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    user = authenticate(
        request,
        phone=phone,
        password=password
    )

    if user is None:
        return Response(
            {"error": "Invalid phone number or password"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    # Generate a refresh token for the authenticated user
    refresh = RefreshToken.for_user(user)

    # Return the tokens and user info
    return Response(
        {
        "message": "Login successful",
        "refresh": str(refresh),
        "access": str(refresh.access_token),
        "user": UserSerializer(user).data,
        },
        status=status.HTTP_200_OK
    )

# Gets and updates a profile (self, or any user for administration)
@api_view(["GET", "PUT", "PATCH"])
@permission_classes([IsAuthenticated])
def profile(request, pk=None):
    user = get_target_user(request, pk)
    if user is None:
        return Response(
            {"detail": "You can only access your own profile."},
            status=status.HTTP_403_FORBIDDEN,
        )

    # GET: view profile
    if request.method == "GET":
        return Response(ProfileSerializer(user).data)

    # PUT/PATCH: update profile
    serializer = ProfileSerializer(
        user, data=request.data, partial=request.method == "PATCH"
    )
    if serializer.is_valid():
        serializer.save()
        return Response({"message": "Updated profile"}, status=status.HTTP_200_OK)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Deletes a profile photo (self, or any user for administration)
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_profile_photo(request, pk=None):
    user = get_target_user(request, pk)
    if user is None:
        return Response(
            {"detail": "You can only change your own photo."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if not user.photo:
        return Response(
            {"message": "No current photo"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user.photo.delete()
    return Response({"message": "Profile photo deleted"}, status=status.HTTP_200_OK)