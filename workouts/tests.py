from django.test import TestCase
from django.contrib.auth.models import User
from .models import Exercise, WorkoutSessison, WorkoutLog, RoutineTemplate, RoutineItem, UserProfile, CustomMeal, DailyFoodLog

from rest_framework.test import APITestCase
from rest_framework import status
from django.urls import reverse
from datetime import date
import uuid 
from unittest.mock import patch

class GymModelsTest(TestCase):
    
    def setUp(self):
        self.user = User.objects.create_user(username='ahmed', password='123')
        
        self.exercise = Exercise.objects.create(
            user=self.user, name='Lat Pulldown', target_muscle='Back'
        )
        
        self.session = WorkoutSessison.objects.create(
            user=self.user, name='Pull Day'
        )
        
        self.template = RoutineTemplate.objects.create(
            user=self.user, name='Hypertrophy Pull'
        )

    def test_exercise_model(self):
        self.assertEqual(self.exercise.name, 'Lat Pulldown')
        self.assertEqual(str(self.exercise), 'Lat Pulldown')

    def test_workout_session_model(self):
        self.assertEqual(self.session.name, 'Pull Day')
        expected_str = f"Pull Day - {self.session.date}"
        self.assertEqual(str(self.session), expected_str)

    def test_workout_log_model(self):
        log = WorkoutLog.objects.create(
            session=self.session, 
            exercise=self.exercise,
            set_number=1, 
            reps=10, 
            weight=50.5
        )
        self.assertEqual(log.reps, 10)
        self.assertEqual(log.weight, 50.5)
        
        self.assertEqual(str(log), 'Lat Pulldown - Set 1')

    def test_routine_template_model(self):
        self.assertEqual(self.template.name, 'Hypertrophy Pull')
        self.assertEqual(str(self.template), 'Hypertrophy Pull')

    def test_routine_item_model(self):
        item = RoutineItem.objects.create(
            template=self.template, 
            exercise=self.exercise, 
            order=2
        )
        self.assertEqual(item.order, 2)
        self.assertEqual(str(item), 'Hypertrophy Pull - Lat Pulldown')
        
#Test Api

class GymApiTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='test_api', password='testpassword123', email='ahmed@test.com')
        
        self.exercise = Exercise.objects.create(
            user=self.user, name='Bench Press', target_muscle='Chest'
        )
        
        self.session = WorkoutSessison.objects.create(
            user=self.user, name='Push Day'
        )
        
        self.exercise_list_url = reverse('exercise-list')
        self.heatmap_url = reverse('analytics-heatmap')
        self.token_url = reverse('token_obtain_pair')
        
    #Authentication Test
    def test_get_jwt_token(self):
        data = {
            'username': 'test_api',
            'password': 'testpassword123'
        }
        response = self.client.post(self.token_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        
    #Exercise View Test
    def test_get_exercise_unauthorized(self):
        response = self.client.get(self.exercise_list_url)
        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED
        )
        
    def test_get_exercise_authorized(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get(self.exercise_list_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], 'Bench Press')
        
    def test_create_exercise(self):
        self.client.force_authenticate(user=self.user)
        data = {
            'name': 'Incline Dumbbell Press',
            'target_muscle': 'Chest, Shoulders'
        }
        response = self.client.post(self.exercise_list_url, data)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Exercise.objects.count(), 2)
        
    #Analytics Test
    def test_muscle_heatmap_logic(self):
        self.client.force_authenticate(user=self.user)
        
        WorkoutLog.objects.create(
            session = self.session, exercise = self.exercise, set_number = 1, reps = 10, weight = 60
        )
        WorkoutLog.objects.create(
            session = self.session, exercise = self.exercise, set_number = 2, reps = 10, weight = 60
        )
        
        response = self.client.get(self.heatmap_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['chest'], 2)



        
        
        

class StartTemplateIntegrationTest(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(username='integration_user', password='123')
        self.client.force_authenticate(user=self.user)

        self.squat = Exercise.objects.create(user=self.user, name='Squat', target_muscle='Legs')
        self.bench = Exercise.objects.create(user=self.user, name='Bench Press', target_muscle='Chest')

        self.template = RoutineTemplate.objects.create(user=self.user, name='Full Body Power')
        RoutineItem.objects.create(template=self.template, exercise=self.squat, order=1)
        RoutineItem.objects.create(template=self.template, exercise=self.bench, order=2)

        self.start_url = reverse('template-start', kwargs={'pk': self.template.id})



    def test_start_template_first_time(self):
        
        response = self.client.post(self.start_url)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        self.assertEqual(WorkoutSessison.objects.count(), 1)
        
        logs = WorkoutLog.objects.all()
        self.assertEqual(logs.count(), 2)
        
        for log in logs:
            self.assertEqual(log.weight, 0.0)
            self.assertEqual(log.reps, 0)



    def test_start_template_with_previous_history(self):
        
        old_session = WorkoutSessison.objects.create(user=self.user, name='Old Full Body')
        
        WorkoutLog.objects.create(session=old_session, exercise=self.squat, set_number=1, reps=10, weight=100)
        WorkoutLog.objects.create(session=old_session, exercise=self.squat, set_number=2, reps=8, weight=110)
        
        WorkoutLog.objects.create(session=old_session, exercise=self.bench, set_number=1, reps=5, weight=80)

        response = self.client.post(self.start_url)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(WorkoutSessison.objects.count(), 2)
        
        new_session = WorkoutSessison.objects.exclude(id=old_session.id).first()

        new_squat_logs = WorkoutLog.objects.filter(session=new_session, exercise=self.squat)
        
        self.assertEqual(new_squat_logs.count(), 2)
        
        self.assertEqual(new_squat_logs.get(set_number=1).weight, 100)
        self.assertEqual(new_squat_logs.get(set_number=2).weight, 110)

        new_bench_logs = WorkoutLog.objects.filter(session=new_session, exercise=self.bench)
        self.assertEqual(new_bench_logs.count(), 1)
        self.assertEqual(new_bench_logs.get(set_number=1).weight, 80)

class NutritionModelsTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='nutrition_user', password='123')
        
        self.profile, created = UserProfile.objects.get_or_create(user=self.user)
        
        self.profile.gender = 'M'
        self.profile.date_of_birth = date(1998, 1, 1)
        self.profile.weight_kg = 80.0
        self.profile.height_cm = 180.0
        self.profile.activity_level = 'ACTIVE'
        self.profile.goal = 'CUT'
        
        self.profile.save()

    def test_user_profile_macro_calculation(self):
        self.assertIsNotNone(self.profile.target_calories)
        self.assertIsNotNone(self.profile.target_protein)
        self.assertIsNotNone(self.profile.target_carbs)
        self.assertIsNotNone(self.profile.target_fats)
        
        self.assertTrue(self.profile.target_calories > 1500)

class NutritionApiTest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='api_nut_user', password='123')
        self.client.force_authenticate(user=self.user)
        
        self.custom_meal_url = reverse('custom-meal-list')
        self.food_log_url = reverse('food-log-list')
        self.summary_url = reverse('nutrition-summary')
        
        self.meal = CustomMeal.objects.create(
            user=self.user,
            name='Test Chicken Rice',
            calories=500,
            protein=40,
            carbs=50,
            fats=10
        )

    def test_create_custom_meal(self):
        data = {
            'name': 'Oats and Whey',
            'calories': 350,
            'protein': 30,
            'carbs': 40,
            'fats': 8
        }
        response = self.client.post(self.custom_meal_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CustomMeal.objects.count(), 2)

    def test_create_daily_food_log_with_custom_meal(self):
        data = {
            'date': str(date.today()),
            'custom_meal': str(self.meal.id),
            'servings': 2.0
        }
        response = self.client.post(self.food_log_url, data)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['calories'], 1000)
        self.assertEqual(response.data['protein'], 80)

    def test_get_daily_summary(self):
        DailyFoodLog.objects.create(
            user=self.user,
            date=date.today(),
            meal_name='Snack',
            servings=1.0,
            calories=200,
            protein=10,
            carbs=20,
            fats=5
        )
        
        response = self.client.get(self.summary_url, {'date': str(date.today())})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['consumed_calories'], 200)

class WorkoutLogAuthorizationTest(APITestCase):

    def setUp(self):
        self.user_a = User.objects.create_user(
            username="user_a",
            password="TestPassword123"
        )

        self.user_b = User.objects.create_user(
            username="user_b",
            password="TestPassword123"
        )

        self.exercise_a = Exercise.objects.create(
            user=self.user_a,
            name="Bench Press",
            target_muscle="Chest"
        )

        self.exercise_b = Exercise.objects.create(
            user=self.user_b,
            name="Squat",
            target_muscle="Legs"
        )

        self.session_a = WorkoutSessison.objects.create(
            user=self.user_a,
            name="Push Day"
        )

        self.session_b = WorkoutSessison.objects.create(
            user=self.user_b,
            name="Leg Day"
        )

        self.log_a = WorkoutLog.objects.create(
            session=self.session_a,
            exercise=self.exercise_a,
            set_number=1,
            reps=10,
            weight=60
        )

        self.log_b = WorkoutLog.objects.create(
            session=self.session_b,
            exercise=self.exercise_b,
            set_number=1,
            reps=10,
            weight=100
        )

        self.log_list_url = reverse("log-list")

        self.log_a_url = reverse(
            "log-detail",
            kwargs={"pk": self.log_a.id}
        )

        self.log_b_url = reverse(
            "log-detail",
            kwargs={"pk": self.log_b.id}
        )

        self.client.force_authenticate(
            user=self.user_a
        )

    def test_can_create_log_with_own_resources(self):
        data = {
            "session": str(self.session_a.id),
            "exercise": str(self.exercise_a.id),
            "set_number": 2,
            "reps": 12,
            "weight": 65
        }

        response = self.client.post(
            self.log_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            WorkoutLog.objects.filter(
                session=self.session_a
            ).count(),
            2
        )

    def test_cannot_read_another_users_log(self):
        response = self.client.get(
            self.log_b_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_cannot_delete_another_users_log(self):
        response = self.client.delete(
            self.log_b_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertTrue(
            WorkoutLog.objects.filter(
                id=self.log_b.id
            ).exists()
        )

    def test_cannot_create_log_in_another_users_session(self):
        data = {
            "session": str(self.session_b.id),
            "exercise": str(self.exercise_a.id),
            "set_number": 2,
            "reps": 10,
            "weight": 60
        }

        response = self.client.post(
            self.log_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            WorkoutLog.objects.count(),
            2
        )

    def test_cannot_create_log_with_another_users_exercise(self):
        data = {
            "session": str(self.session_a.id),
            "exercise": str(self.exercise_b.id),
            "set_number": 2,
            "reps": 10,
            "weight": 60
        }

        response = self.client.post(
            self.log_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            WorkoutLog.objects.count(),
            2
        )

    def test_cannot_move_log_to_another_users_session(self):
        response = self.client.patch(
            self.log_a_url,
            {
                "session": str(self.session_b.id)
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.log_a.refresh_from_db()

        self.assertEqual(
            self.log_a.session_id,
            self.session_a.id
        )

    def test_cannot_change_log_to_another_users_exercise(self):
        response = self.client.patch(
            self.log_a_url,
            {
                "exercise": str(self.exercise_b.id)
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.log_a.refresh_from_db()

        self.assertEqual(
            self.log_a.exercise_id,
            self.exercise_a.id
        )

    def test_can_update_own_log(self):
        response = self.client.patch(
            self.log_a_url,
            {
                "reps": 12,
                "weight": 70
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.log_a.refresh_from_db()

        self.assertEqual(self.log_a.reps, 12)
        self.assertEqual(self.log_a.weight, 70)

        self.assertEqual(
            self.log_a.session_id,
            self.session_a.id
        )

        self.assertEqual(
            self.log_a.exercise_id,
            self.exercise_a.id
        )
    def test_cannot_update_another_users_log(self):
        response = self.client.patch(
            self.log_b_url,
            {
                "weight": 150
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.log_b.refresh_from_db()

        self.assertEqual(
            self.log_b.weight,
            100
        )

class RoutineTemplateAuthorizationTest(APITestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user_a = User.objects.create_user(
            username="template_user_a",
            password="TestPassword123"
        )

        cls.user_b = User.objects.create_user(
            username="template_user_b",
            password="TestPassword123"
        )

        cls.exercise_a = Exercise.objects.create(
            user=cls.user_a,
            name="Bench Press",
            target_muscle="Chest"
        )

        cls.exercise_a2 = Exercise.objects.create(
            user=cls.user_a,
            name="Shoulder Press",
            target_muscle="Shoulders"
        )

        cls.exercise_b = Exercise.objects.create(
            user=cls.user_b,
            name="Squat",
            target_muscle="Legs"
        )

        cls.template_b = RoutineTemplate.objects.create(
            user=cls.user_b,
            name="Private Leg Day"
        )

        RoutineItem.objects.create(
            template=cls.template_b,
            exercise=cls.exercise_b,
            order=0
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user_a)

        self.template_list_url = reverse("template-list")

    def test_can_create_template_with_own_exercises(self):
        data = {
            "name": "Push Day",
            "exercise_ids": [
                str(self.exercise_a.id),
                str(self.exercise_a2.id)
            ]
        }

        response = self.client.post(
            self.template_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        template = RoutineTemplate.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(template.user_id, self.user_a.id)

        items = template.items.order_by("order")

        self.assertEqual(items.count(), 2)

        self.assertEqual(
            list(items.values_list("exercise_id", flat=True)),
            [self.exercise_a.id, self.exercise_a2.id]
        )

    def test_cannot_create_template_with_another_users_exercise(self):
        data = {
            "name": "Unauthorized Template",
            "exercise_ids": [
                str(self.exercise_b.id)
            ]
        }

        response = self.client.post(
            self.template_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            RoutineTemplate.objects.filter(
                user=self.user_a
            ).count(),
            0
        )

        self.assertEqual(RoutineItem.objects.count(), 1)

    def test_rejects_template_with_mixed_exercise_ownership(self):
        data = {
            "name": "Mixed Template",
            "exercise_ids": [
                str(self.exercise_a.id),
                str(self.exercise_b.id)
            ]
        }

        response = self.client.post(
            self.template_list_url,
            data,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            RoutineTemplate.objects.filter(
                user=self.user_a
            ).exists()
        )

        self.assertEqual(
            RoutineItem.objects.count(),
            1
        )

    def test_cannot_start_another_users_template(self):
        start_url = reverse(
            "template-start",
            kwargs={"pk": self.template_b.id}
        )

        response = self.client.post(
            start_url,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.assertEqual(
            WorkoutSessison.objects.count(),
            0
        )

        self.assertEqual(
            WorkoutLog.objects.count(),
            0
        )
    def test_rejects_nonexistent_exercise(self):
        response = self.client.post(
            self.template_list_url,
            {
                "name": "Invalid Template",
                "exercise_ids": [
                    str(self.exercise_a.id),
                    str(uuid.uuid4())
                ]
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertFalse(
            RoutineTemplate.objects.filter(
                user=self.user_a
            ).exists()
        )

        self.assertEqual(
            RoutineItem.objects.count(),
            1
        )
    def test_template_creation_rolls_back_on_failure(self):

        with patch.object(
            RoutineItem.objects,
            "bulk_create",
            side_effect=RuntimeError("Simulated database failure")
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated database failure"
            ):
                self.client.post(
                    self.template_list_url,
                    {
                        "name": "Rollback Template",
                        "exercise_ids": [
                            str(self.exercise_a.id),
                            str(self.exercise_a2.id)
                        ]
                    },
                    format="json"
                )

        self.assertFalse(
            RoutineTemplate.objects.filter(
                user=self.user_a
            ).exists()
        )

        self.assertEqual(
            RoutineItem.objects.count(),
            1
        )

    def test_cannot_start_template_with_unauthorized_items(self):

        template = RoutineTemplate.objects.create(
            user=self.user_a,
            name="Invalid Legacy Template"
        )

        RoutineItem.objects.create(
            template=template,
            exercise=self.exercise_b,
            order=0
        )

        response = self.client.post(
            reverse(
                "template-start",
                kwargs={"pk": template.id}
            ),
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            WorkoutSessison.objects.count(),
            0
        )

        self.assertEqual(
            WorkoutLog.objects.count(),
            0
        )
    def test_start_template_rolls_back_on_failure(self):

        template = RoutineTemplate.objects.create(
            user=self.user_a,
            name="Valid Template"
        )

        RoutineItem.objects.create(
            template=template,
            exercise=self.exercise_a,
            order=0
        )

        start_url = reverse(
            "template-start",
            kwargs={"pk": template.id}
        )

        with patch.object(
            WorkoutLog.objects,
            "bulk_create",
            side_effect=RuntimeError("Simulated log failure")
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Simulated log failure"
            ):
                self.client.post(
                    start_url,
                    format="json"
                )

        self.assertEqual(
            WorkoutSessison.objects.count(),
            0
        )

        self.assertEqual(
            WorkoutLog.objects.count(),
            0
        )

class NutritionAuthorizationTest(APITestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user_a = User.objects.create_user(
            username="nutrition_user_a",
            password="TestPassword123"
        )

        cls.user_b = User.objects.create_user(
            username="nutrition_user_b",
            password="TestPassword123"
        )

        cls.meal_a = CustomMeal.objects.create(
            user=cls.user_a,
            name="Oats and Whey",
            calories=350,
            protein=30,
            carbs=50,
            fats=8
        )

        cls.meal_b = CustomMeal.objects.create(
            user=cls.user_b,
            name="Chicken and Rice",
            calories=500,
            protein=40,
            carbs=60,
            fats=11
        )

        cls.log_a = DailyFoodLog.objects.create(
            user=cls.user_a,
            date=date.today(),
            custom_meal=cls.meal_a,
            meal_name=cls.meal_a.name,
            servings=1,
            calories=350,
            protein=30,
            carbs=50,
            fats=8
        )

        cls.log_b = DailyFoodLog.objects.create(
            user=cls.user_b,
            date=date.today(),
            custom_meal=cls.meal_b,
            meal_name=cls.meal_b.name,
            servings=1,
            calories=500,
            protein=40,
            carbs=60,
            fats=11
        )

    def setUp(self):

        self.client.force_authenticate(
            user=self.user_a
        )

        self.food_log_url = reverse("food-log-list")

        self.log_a_url = reverse(
            "food-log-detail",
            kwargs={"pk": self.log_a.id}
        )

        self.log_b_url = reverse(
            "food-log-detail",
            kwargs={"pk": self.log_b.id}
        )

        self.meal_b_url = reverse(
            "custom-meal-detail",
            kwargs={"pk": self.meal_b.id}
        )

    def test_can_create_food_log_with_own_meal(self):

        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "custom_meal": str(self.meal_a.id),
                "servings": 2
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            response.data["calories"],
            700
        )

        self.assertEqual(
            response.data["protein"],
            60
        )

        new_log = DailyFoodLog.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(
            new_log.user_id,
            self.user_a.id
        )

        self.assertEqual(
            new_log.custom_meal_id,
            self.meal_a.id
        )

    def test_cannot_create_food_log_with_another_users_meal(self):

        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "custom_meal": str(self.meal_b.id),
                "servings": 2
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            DailyFoodLog.objects.count(),
            2
        )

    def test_cannot_change_food_log_to_another_users_meal(self):

        response = self.client.patch(
            self.log_a_url,
            {
                "custom_meal": str(self.meal_b.id)
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.log_a.refresh_from_db()

        self.assertEqual(
            self.log_a.custom_meal_id,
            self.meal_a.id
        )

        self.assertEqual(
            self.log_a.calories,
            350
        )

    def test_cannot_read_another_users_food_log(self):

        response = self.client.get(
            self.log_b_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_cannot_update_another_users_food_log(self):

        response = self.client.patch(
            self.log_b_url,
            {
                "servings": 5
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )

        self.log_b.refresh_from_db()

        self.assertEqual(
            self.log_b.servings,
            1
        )

    def test_cannot_read_another_users_custom_meal(self):

        response = self.client.get(
            self.meal_b_url
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND
        )
    def test_can_create_manual_food_log_without_custom_meal(self):
        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "meal_name": "Banana",
                "servings": 1,
                "calories": 95,
                "protein": 1,
                "carbs": 25,
                "fats": 0
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        log = DailyFoodLog.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(log.user_id, self.user_a.id)
        self.assertIsNone(log.custom_meal_id)
        self.assertEqual(log.meal_name, "Banana")
        self.assertEqual(log.calories, 95)

    def test_can_create_manual_food_log_with_null_custom_meal(self):
        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "custom_meal": None,
                "meal_name": "Apple",
                "servings": 2,
                "calories": 80,
                "protein": 0,
                "carbs": 20,
                "fats": 0
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        log = DailyFoodLog.objects.get(
            id=response.data["id"]
        )

        self.assertIsNone(log.custom_meal_id)
        self.assertEqual(log.calories, 160)
        self.assertEqual(log.carbs, 40)

    def test_rejects_nonexistent_custom_meal(self):
        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "custom_meal": str(uuid.uuid4()),
                "servings": 1
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            DailyFoodLog.objects.count(),
            2
        )

    def test_can_update_own_food_log_details(self):
        response = self.client.patch(
            self.log_a_url,
            {
                "details": "Breakfast after workout"
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.log_a.refresh_from_db()

        self.assertEqual(
            self.log_a.details,
            "Breakfast after workout"
        )

        self.assertEqual(
            self.log_a.custom_meal_id,
            self.meal_a.id
        )

        self.assertEqual(
            self.log_a.calories,
            350
        )

class NutritionValidationTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="nutrition_validation_user",
            password="TestPassword123"
        )

        cls.meal = CustomMeal.objects.create(
            user=cls.user,
            name="Chicken and Rice",
            calories=500,
            protein=40,
            carbs=60,
            fats=10
        )

    def setUp(self):
        self.client.force_authenticate(user=self.user)

        self.food_log_url = reverse("food-log-list")
        self.custom_meal_url = reverse("custom-meal-list")

    def manual_payload(self, **overrides):
        payload = {
            "date": str(date.today()),
            "meal_name": "Test Meal",
            "servings": 1,
            "calories": 400,
            "protein": 30,
            "carbs": 50,
            "fats": 10
        }

        payload.update(overrides)

        return payload

    def custom_meal_payload(self, **overrides):
        payload = {
            "name": "New Custom Meal",
            "calories": 400,
            "protein": 30,
            "carbs": 50,
            "fats": 10
        }

        payload.update(overrides)

        return payload
    
    def test_rejects_negative_custom_meal_macros(self):

        for field in ["calories", "protein", "carbs", "fats"]:

            with self.subTest(field=field):

                before_count = CustomMeal.objects.count()

                response = self.client.post(
                    self.custom_meal_url,
                    self.custom_meal_payload(**{field: -10}),
                    format="json"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )

                self.assertEqual(
                    CustomMeal.objects.count(),
                    before_count
                )

    def test_rejects_invalid_manual_macros(self):

    # Allow us to inspect HTTP 500 responses
    # instead of re-raising server exceptions.
        self.client.raise_request_exception = False

        invalid_values = [
            -10,
            "hello",
            None,
            12.5,
            1000001
        ]

        for field in ["calories", "protein", "carbs", "fats"]:

            for value in invalid_values:

                with self.subTest(field=field, value=value):

                    before_count = DailyFoodLog.objects.count()

                    response = self.client.post(
                        self.food_log_url,
                        self.manual_payload(**{field: value}),
                        format="json"
                    )

                    self.assertEqual(
                        response.status_code,
                        status.HTTP_400_BAD_REQUEST
                    )

                    self.assertEqual(
                        DailyFoodLog.objects.count(),
                        before_count
                    )

    def test_requires_all_manual_macros(self):

        for field in ["calories", "protein", "carbs", "fats"]:

            with self.subTest(field=field):

                payload = self.manual_payload()
                payload.pop(field)

                before_count = DailyFoodLog.objects.count()

                response = self.client.post(
                    self.food_log_url,
                    payload,
                    format="json"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )

                self.assertEqual(
                    DailyFoodLog.objects.count(),
                    before_count
                )

    def test_requires_name_for_manual_food_log(self):

        payload = self.manual_payload()
        payload.pop("meal_name")

        before_count = DailyFoodLog.objects.count()

        response = self.client.post(
            self.food_log_url,
            payload,
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            DailyFoodLog.objects.count(),
            before_count
        )

    def test_rejects_invalid_servings(self):

        self.client.raise_request_exception = False

        invalid_servings = [
            0,
            -1,
            101,
            "NaN",
            "Infinity",
            "hello"
        ]

        for value in invalid_servings:

            with self.subTest(servings=value):

                before_count = DailyFoodLog.objects.count()

                response = self.client.post(
                    self.food_log_url,
                    {
                        "date": str(date.today()),
                        "custom_meal": str(self.meal.id),
                        "servings": value
                    },
                    format="json"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )

                self.assertEqual(
                    DailyFoodLog.objects.count(),
                    before_count
                )

    def test_saved_meal_uses_server_nutrition_values(self):

        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "custom_meal": str(self.meal.id),
                "servings": 2,

                "calories": 1,
                "protein": 1,
                "carbs": 1,
                "fats": 1
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        log = DailyFoodLog.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(log.calories, 1000)
        self.assertEqual(log.protein, 80)
        self.assertEqual(log.carbs, 120)
        self.assertEqual(log.fats, 20)

    def test_accepts_zero_macros_and_fractional_servings(self):

        response = self.client.post(
            self.food_log_url,
            {
                "date": str(date.today()),
                "meal_name": "Test Drink",
                "servings": 0.5,
                "calories": 100,
                "protein": 0,
                "carbs": 24,
                "fats": 0
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        log = DailyFoodLog.objects.get(
            id=response.data["id"]
        )

        self.assertEqual(log.servings, 0.5)
        self.assertEqual(log.calories, 50)
        self.assertEqual(log.protein, 0)
        self.assertEqual(log.carbs, 12)
        self.assertEqual(log.fats, 0)

    def test_rejects_invalid_custom_meal_update(self):

        url = reverse(
            "custom-meal-detail",
            kwargs={"pk": self.meal.id}
        )

        for field in (
            "calories", "protein", "carbs", "fats"
        ):

            original_value = getattr(self.meal, field)

            for value in [-10, 1000001]:

                with self.subTest(field=field, value=value):

                    response = self.client.patch(
                        url,
                        {field: value},
                        format="json"
                    )

                    self.assertEqual(
                        response.status_code,
                        status.HTTP_400_BAD_REQUEST
                    )

                    self.meal.refresh_from_db()

                    self.assertEqual(
                        getattr(self.meal, field),
                        original_value
                    )

    def test_cannot_update_historical_nutrition_fields(self):

        log = DailyFoodLog.objects.create(
            user=self.user,
            custom_meal=self.meal,
            meal_name=self.meal.name,
            servings=2,
            calories=1000,
            protein=80,
            carbs=120,
            fats=20
        )

        url = reverse(
            "food-log-detail",
            kwargs={"pk": log.id}
        )

        invalid_updates = {
            "servings": 3,
            "calories": 1500,
            "protein": 100,
            "carbs": 200,
            "fats": 50,
            "custom_meal": None,
            "meal_name": "Changed Meal"
        }

        for field, value in invalid_updates.items():

            with self.subTest(field=field):

                response = self.client.patch(
                    url,
                    {field: value},
                    format="json"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )

        log.refresh_from_db()

        self.assertEqual(log.servings, 2)
        self.assertEqual(log.calories, 1000)
        self.assertEqual(log.protein, 80)
        self.assertEqual(log.carbs, 120)
        self.assertEqual(log.fats, 20)
        self.assertEqual(log.custom_meal_id, self.meal.id)
        self.assertEqual(log.meal_name, self.meal.name)

    def test_saved_meal_update_preserves_existing_log(self):

        log = DailyFoodLog.objects.create(
            user=self.user,
            custom_meal=self.meal,
            meal_name=self.meal.name,
            servings=2,
            calories=1000,
            protein=80,
            carbs=120,
            fats=20
        )

        url = reverse(
            "custom-meal-detail",
            kwargs={"pk": self.meal.id}
        )

        response = self.client.patch(
            url,
            {"calories": 600},
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.meal.refresh_from_db()
        log.refresh_from_db()

        self.assertEqual(self.meal.calories, 600)
        self.assertEqual(log.calories, 1000)

    def test_rejects_invalid_legacy_saved_meal(self):

        invalid_meal = CustomMeal.objects.create(
            user=self.user,
            name="Invalid Legacy Meal",
            calories=-500,
            protein=40,
            carbs=50,
            fats=10
        )

        before_count = DailyFoodLog.objects.count()

        response = self.client.post(
            self.food_log_url,
            {
                "custom_meal": str(invalid_meal.id),
                "servings": 2
            },
            format="json"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            DailyFoodLog.objects.count(),
            before_count
        )

    def test_rejects_invalid_manual_meal_names(self):

        invalid_names = [
            "",
            "   ",
            "A" * 301
        ]

        for name in invalid_names:

            with self.subTest(name=name):

                before_count = DailyFoodLog.objects.count()

                response = self.client.post(
                    self.food_log_url,
                    self.manual_payload(meal_name=name),
                    format="json"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST
                )

                self.assertEqual(
                    DailyFoodLog.objects.count(),
                    before_count
                )