from django.contrib.auth.models import User
from rest_framework import serializers
from .models import Exercise, RoutineItem, RoutineTemplate, WorkoutSessison, WorkoutLog, UserProfile, CustomMeal, DailyFoodLog
from rest_framework.validators import UniqueValidator
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.db import transaction
import math

MAX_NUTRITION_VALUE = 1_000_000
MAX_SERVINGS = 100

NUTRITION_FIELDS = (
    "calories",
    "protein",
    "carbs",
    "fats",
)

class ExerciseSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username') # NEW

    class Meta:
        model = Exercise
        fields = '__all__'
        
class WorkoutLogSerializer(serializers.ModelSerializer):

    session = serializers.PrimaryKeyRelatedField(
        queryset=WorkoutSessison.objects.none()
    )

    exercise = serializers.PrimaryKeyRelatedField(
        queryset=Exercise.objects.none()
    )

    exercise_name = serializers.ReadOnlyField(
        source='exercise.name'
    )

    video_url = serializers.ReadOnlyField(
        source='exercise.video_url'
    )

    video_file = serializers.SerializerMethodField()

    class Meta:
        model = WorkoutLog
        fields = '__all__'

    def get_fields(self):
        fields = super().get_fields()

        request = self.context.get('request')

        if request is not None and request.user.is_authenticated:

            fields['session'].queryset = (
                WorkoutSessison.objects.filter(
                    user=request.user
                )
            )

            fields['exercise'].queryset = (
                Exercise.objects.filter(
                    user=request.user
                )
            )

        return fields

    def get_video_file(self, obj):
        if obj.exercise and obj.exercise.video_file:
            return obj.exercise.video_file.url

        return None


class WorkoutSessionSerializer(serializers.ModelSerializer):
    logs = WorkoutLogSerializer(many=True, read_only=True)
    user = serializers.ReadOnlyField(source='user.username') # NEW
    
    class Meta:
        model = WorkoutSessison
        fields = '__all__'
        
class RegisterSerializer(serializers.ModelSerializer):
    
    email = serializers.EmailField(
        required=True,
        validators=[UniqueValidator(queryset=User.objects.all(), message="A user with that email already exists.")]
    )
    first_name = serializers.CharField(required=True, max_length=50)
    last_name = serializers.CharField(required=True, max_length=50)
    
    class Meta:
        model = User
        fields = ('username', 'password', 'email', 'first_name', 'last_name')
        extra_kwargs = {'password': {'write_only': True}}
        
        
    def validate_password(self, value):
        if len(value) < 8:
            raise serializers.ValidationError("Password must be at least 8 characters long.")
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Password must contain at least one digit.")
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Password must contain at least one letter.")
        return value
 
 
    
    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            password=validated_data['password'],
            email=validated_data['email'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
        )
        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        
        token['first_name'] = user.first_name
        
        if hasattr(user, 'profile'):
            token['has_seen_onboarding'] = user.profile.has_seen_onboarding
        else:
            token['has_seen_onboarding'] = False
       
        return token
    
    
# Template Serializers
class RoutineItemSerializer(serializers.ModelSerializer):
    exercise_name = serializers.ReadOnlyField(source='exercise.name')

    class Meta:
        model = RoutineItem
        fields = ('id', 'template', 'exercise', 'exercise_name', 'order')

class RoutineTemplateSerializer(serializers.ModelSerializer):

    items = RoutineItemSerializer(
        many=True,
        read_only=True
    )

    exercise_ids = serializers.ListField(
        child=serializers.UUIDField(),
        write_only=True,
        required=False
    )

    class Meta:
        model = RoutineTemplate
        fields = (
            'id',
            'name',
            'items',
            'exercise_ids',
            'created_at'
        )

    def validate_exercise_ids(self, value):
        request = self.context.get('request')

        if request is None or not request.user.is_authenticated:
            raise serializers.ValidationError(
                "Authentication is required."
            )

        requested_ids = set(value)

        allowed_ids = set(
            Exercise.objects.filter(
                user=request.user,
                id__in=requested_ids
            ).values_list('id', flat=True)
        )

        if requested_ids != allowed_ids:
            raise serializers.ValidationError(
                "One or more exercises are invalid or unavailable."
            )

        return value

    @transaction.atomic
    def create(self, validated_data):
        exercise_ids = validated_data.pop(
            'exercise_ids', []
        )

        template = RoutineTemplate.objects.create(
            **validated_data
        )

        items = [
            RoutineItem(
                template=template,
                exercise_id=exercise_id,
                order=index
            )
            for index, exercise_id in enumerate(exercise_ids)
        ]

        RoutineItem.objects.bulk_create(items)

        return template
    
class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = [
            'gender', 'date_of_birth', 'weight_kg', 'height_cm', 
            'activity_level', 'goal', 'target_calories', 
            'target_protein', 'target_carbs', 'target_fats',
            'has_seen_onboarding'
        ]
        read_only_fields = ['target_calories', 'target_protein', 'target_carbs', 'target_fats', 'has_seen_onboarding']


class CustomMealSerializer(serializers.ModelSerializer):

    user = serializers.ReadOnlyField(
        source="user.username"
    )

    class Meta:
        model = CustomMeal
        fields = "__all__"

        extra_kwargs = {
            field: {
                "min_value": 0,
                "max_value": MAX_NUTRITION_VALUE
            }
            for field in NUTRITION_FIELDS
        }

class DailyFoodLogSerializer(serializers.ModelSerializer):

    user = serializers.ReadOnlyField(
        source="user.username"
    )

    custom_meal = serializers.PrimaryKeyRelatedField(
        queryset=CustomMeal.objects.none(),
        required=False,
        allow_null=True
    )

    meal_name = serializers.CharField(
        required=False,
        max_length=300,
        allow_blank=False
    )

    servings = serializers.FloatField(
        required=False,
        max_value=MAX_SERVINGS
    )

    calories = serializers.IntegerField(
        min_value=0,
        max_value=MAX_NUTRITION_VALUE,
        required=False
    )

    protein = serializers.IntegerField(
        min_value=0,
        max_value=MAX_NUTRITION_VALUE,
        required=False
    )

    carbs = serializers.IntegerField(
        min_value=0,
        max_value=MAX_NUTRITION_VALUE,
        required=False
    )

    fats = serializers.IntegerField(
        min_value=0,
        max_value=MAX_NUTRITION_VALUE,
        required=False
    )

    class Meta:
        model = DailyFoodLog
        fields = "__all__"

    def get_fields(self):
        fields = super().get_fields()

        request = self.context.get("request")

        if request is not None and request.user.is_authenticated:
            fields["custom_meal"].queryset = (
                CustomMeal.objects.filter(
                    user=request.user
                )
            )

        return fields

    def validate_servings(self, value):

        if not math.isfinite(value):
            raise serializers.ValidationError(
                "Servings must be a finite number."
            )

        if value <= 0:
            raise serializers.ValidationError(
                "Servings must be greater than zero."
            )

        return value

    def validate(self, attrs):

        # Protect historical nutrition data during updates.
        if self.instance is not None:

            protected_fields = (
                "custom_meal",
                "meal_name",
                "servings",
                *NUTRITION_FIELDS
            )

            errors = {
                field: (
                    "This field cannot be updated "
                    "after the food log is created."
                )
                for field in protected_fields
                if field in attrs
            }

            if errors:
                raise serializers.ValidationError(errors)

            return attrs

        # Creation validation.
        custom_meal = attrs.get("custom_meal")

        if custom_meal is not None:

            # Protect against invalid legacy saved meals.
            for field in NUTRITION_FIELDS:

                value = getattr(custom_meal, field)

                if not 0 <= value <= MAX_NUTRITION_VALUE:
                    raise serializers.ValidationError({
                        "custom_meal": (
                            "This saved meal contains "
                            "invalid nutrition values."
                        )
                    })

        else:

            errors = {}

            if not attrs.get("meal_name"):
                errors["meal_name"] = (
                    "Meal name is required "
                    "for manual food logging."
                )

            for field in NUTRITION_FIELDS:

                if field not in attrs:
                    errors[field] = (
                        "This field is required "
                        "for manual food logging."
                    )

            if errors:
                raise serializers.ValidationError(errors)

        return attrs

    def create(self, validated_data):

        custom_meal = validated_data.get("custom_meal")

        servings = validated_data.get("servings", 1.0)

        if custom_meal is not None:

            validated_data["meal_name"] = custom_meal.name

            for field in NUTRITION_FIELDS:

                validated_data[field] = int(
                    getattr(custom_meal, field) * servings
                )

        else:

            for field in NUTRITION_FIELDS:

                validated_data[field] = int(
                    validated_data[field] * servings
                )

        return super().create(validated_data)