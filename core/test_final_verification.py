"""Workflow, permission, UI validation, history and reporting regression tests."""
from django.test import TestCase
from datetime import timedelta
from unittest.mock import patch
from django.utils import timezone
from django.contrib import admin
from django.urls import reverse
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError, PermissionDenied
from .models import (
    AcademyUnit, Location, EquipmentCategory, ProblemType, Equipment,
    MaintenanceGroup, Profile, GroupMembership, CoordinatorScope,
    TechnicianCompetency, MaintenanceRequest as R, StatusHistory,
    AssignmentHistory, WorkLog, DueDateHistory,
)
from .services import perform_action, can_view, role


class FinalVerificationTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(username="security_admin", password="TemporaryTest123!", is_staff=True, is_superuser=True)
        self.profile = Profile.objects.create(user=self.admin_user, role=Profile.ADMIN)

    def test_admin_creates_requester_and_changes_role_and_activity(self):
        self.client.force_login(self.admin_user)
        add = reverse('admin:auth_user_add')
        data = {'username':'new_requester','password1':'StrongNewDemo123!',
                'password2':'StrongNewDemo123!','usable_password':'true',
                'liat_profile-TOTAL_FORMS':'1','liat_profile-INITIAL_FORMS':'0',
                'liat_profile-MIN_NUM_FORMS':'0','liat_profile-MAX_NUM_FORMS':'1',
                'liat_profile-0-role':Profile.REQUESTER,
                'liat_profile-0-account_type':'student'}
        response = self.client.post(add, data)
        self.assertEqual(response.status_code,302, str(response.context and response.context.get('adminform')))
        user = User.objects.get(username='new_requester')
        p, _ = Profile.objects.get_or_create(user=user,defaults={'role':Profile.REQUESTER})
        change = reverse('admin:core_profile_change',args=[p.pk])
        response = self.client.post(change,{'user':user.pk,'role':Profile.ADMIN,'account_type':'student','unit':''})
        self.assertEqual(response.status_code,302)
        user.refresh_from_db()
        self.assertTrue(user.is_staff and user.is_superuser)
        response = self.client.post(change,{'user':user.pk,'role':Profile.REQUESTER,'account_type':'student','unit':''})
        self.assertEqual(response.status_code,302)
        user.refresh_from_db()
        self.assertFalse(user.is_staff or user.is_superuser)
        change_user = reverse('admin:auth_user_change',args=[user.pk])
        for active in (False,True):
            data.update({'username':user.username,'liat_profile-TOTAL_FORMS':'1',
                         'liat_profile-INITIAL_FORMS':'1','liat_profile-0-id':p.pk,
                         'liat_profile-0-user':user.pk, 'date_joined_0':user.date_joined.date().isoformat(), 'date_joined_1':user.date_joined.strftime('%H:%M:%S')})
            data.pop('password1',None); data.pop('password2',None)
            if active: data['is_active']='on'
            else: data.pop('is_active',None)
            response=self.client.post(change_user,data)
            self.assertEqual(response.status_code,302,str(response.context["adminform"].form.errors)+str([f.formset.errors for f in response.context["inline_admin_formsets"]]) if response.status_code==200 else "")
            user.refresh_from_db()
            self.assertEqual(user.is_active,active)

    def test_admin_creates_and_edits_master_data(self):
        self.client.force_login(self.admin_user)
        def add(model, data):
            response=self.client.post(reverse('admin:core_'+model._meta.model_name+'_add'),data)
            self.assertEqual(response.status_code,302)
            return model.objects.latest('pk')
        unit=add(AcademyUnit,{'name':'Science'})
        loc=add(Location,{'unit':unit.pk,'building':'LIAT','room':'B01'})
        cat=add(EquipmentCategory,{'name':'Microscope'})
        problem=add(ProblemType,{'name':'Optical fault'})
        group=add(MaintenanceGroup,{'name':'Laboratory support'})
        asset=add(Equipment,{'asset_tag':'MIC-01','name':'Microscope','category':cat.pk,'location':loc.pk,'active':'on'})
        self.assertEqual(asset.location.unit,unit)
        response=self.client.post(reverse('admin:core_equipment_change',args=[asset.pk]),{'asset_tag':asset.asset_tag,'name':'Optical microscope','category':cat.pk,'location':loc.pk,'active':'on'})
        self.assertEqual(response.status_code,302)
        asset.refresh_from_db()
        self.assertEqual(asset.name,'Optical microscope')
        self.assertEqual(problem.name,'Optical fault')
        self.assertEqual(group.name,'Laboratory support')

    def test_password_storage_uses_hash_and_rejects_wrong_password(self):
        from django.contrib.auth import authenticate
        from django.contrib.auth.hashers import identify_hasher
        account=User.objects.get(pk=self.admin_user.pk)
        self.assertNotEqual(account.password,'TemporaryTest123!')
        self.assertTrue(identify_hasher(account.password).algorithm)
        self.assertTrue(account.check_password('TemporaryTest123!'))
        self.assertIsNone(authenticate(username=account.username,password='wrong-password'))

    def test_due_date_rollback_if_deadline_history_fails(self):
        unit=AcademyUnit.objects.create(name='Testing')
        loc=Location.objects.create(unit=unit,room='A01')
        cat=EquipmentCategory.objects.create(name='Test device')
        problem=ProblemType.objects.create(name='Failure')
        asset=Equipment.objects.create(asset_tag='T01',name='Device',category=cat,location=loc)
        requester=User.objects.create_user('rollback_requester',password='TemporaryTest123!')
        Profile.objects.create(user=requester,role=Profile.REQUESTER)
        coord=User.objects.create_user('rollback_coord',password='TemporaryTest123!')
        Profile.objects.create(user=coord,role=Profile.COORDINATOR)
        group=MaintenanceGroup.objects.create(name='Test group')
        CoordinatorScope.objects.create(coordinator=coord,group=group)
        req=R.objects.create(equipment=asset,reporter=requester,problem_type=problem,title='Test failure',description='Device failed')
        perform_action(req.pk,coord,'review')
        original=timezone.now()+timedelta(days=2)
        perform_action(req.pk,coord,'set_due',reason='Original deadline',due_at=original)
        with patch('core.services.DueDateHistory.objects.create',side_effect=RuntimeError('Injected history error')):
            with self.assertRaises(RuntimeError):
                perform_action(req.pk,coord,'set_due',reason='New deadline',due_at=original+timedelta(days=1))
        req.refresh_from_db()
        self.assertEqual(req.due_at,original)
        self.assertEqual(req.status,R.UNDER_REVIEW)
        self.assertEqual(DueDateHistory.objects.filter(request=req).count(),1)
