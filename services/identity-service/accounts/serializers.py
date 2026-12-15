from django.contrib.auth import password_validation
from rest_framework import exceptions, serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Role, User

PUBLIC_FIELDS = [
    "id", "email", "first_name", "last_name", "full_name", "role", "phone",
    "student_number", "residence", "room", "company_name", "is_active", "date_joined",
]


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = PUBLIC_FIELDS
        read_only_fields = ["id", "role", "is_active", "date_joined", "full_name"]


class _PasswordMixin(serializers.Serializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password_confirm = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({"password_confirm": "The two passwords do not match."})
        candidate = User(**{k: v for k, v in attrs.items() if k != "password"})
        password_validation.validate_password(attrs["password"], candidate)
        return attrs

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email address is already used.")
        return value


class StudentRegistrationSerializer(_PasswordMixin, serializers.ModelSerializer):
    """UC-VIS-01: self-registration always creates a STUDENT."""

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "student_number", "residence", "room", "phone",
                  "password", "password_confirm"]
        extra_kwargs = {"student_number": {"required": True, "allow_null": False},
                        "residence": {"required": True, "allow_blank": False}}

    def create(self, validated_data):
        return User.objects.create_user(role=Role.STUDENT, **validated_data)


class EmployerRegistrationSerializer(_PasswordMixin, serializers.ModelSerializer):
    """Extension: a local business creates its own account (offers still need admin approval)."""

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "company_name", "phone", "password", "password_confirm"]
        extra_kwargs = {"company_name": {"required": True, "allow_blank": False}}

    def create(self, validated_data):
        return User.objects.create_user(role=Role.EMPLOYER, **validated_data)


def add_identity_claims(token, user):
    token["role"] = user.role
    token["email"] = user.email
    token["name"] = user.full_name
    if user.company_name:
        token["company"] = user.company_name
    return token


class LoginSerializer(TokenObtainPairSerializer):
    """UC-USR-01. Claims are what other services use to identify the user."""

    default_error_messages = {"no_active_account": "Incorrect email or password."}

    @classmethod
    def get_token(cls, user):
        return add_identity_claims(super().get_token(user), user)

    def validate(self, attrs):
        email = attrs.get("email", "").lower()
        attrs["email"] = email
        user = User.objects.filter(email=email).first()
        if user and not user.is_active and user.check_password(attrs.get("password", "")):
            # 2b: suspended account (only revealed when the password is right).
            raise exceptions.AuthenticationFailed(
                "Your account is suspended. Please contact the residence administration.", code="account_suspended"
            )
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class RefreshSerializer(TokenRefreshSerializer):
    """Refuses refresh for suspended/deleted accounts and re-issues fresh claims."""

    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        user = User.objects.filter(pk=refresh.get(api_settings.USER_ID_CLAIM)).first()
        if user is None or not user.is_active:
            raise exceptions.AuthenticationFailed("Session no longer valid.", code="session_invalid")
        data = super().validate(attrs)
        if "refresh" in data:
            new_refresh = RefreshToken(data["refresh"])
            add_identity_claims(new_refresh, user)
            data["refresh"] = str(new_refresh)
            data["access"] = str(new_refresh.access_token)
        return data


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ProfileSerializer(serializers.ModelSerializer):
    """UC-USR-03: role and status cannot be changed here."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = PUBLIC_FIELDS
        read_only_fields = ["id", "role", "is_active", "date_joined", "full_name", "student_number"]

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("This email address is already used.")
        return value


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError({"current_password": "The current password is incorrect."})
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "The two passwords do not match."})
        password_validation.validate_password(attrs["new_password"], user)
        return attrs


class AdminUserCreateSerializer(_PasswordMixin, serializers.ModelSerializer):
    """Administrators create other administrators (and may create accounts of any role)."""

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "role", "phone", "student_number", "residence", "room",
                  "company_name", "password", "password_confirm"]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs.get("role") == Role.EMPLOYER and not attrs.get("company_name"):
            raise serializers.ValidationError({"company_name": "Required for a local business account."})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)
