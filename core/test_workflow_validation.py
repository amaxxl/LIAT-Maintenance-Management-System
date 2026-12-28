from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import (
    AcademyUnit, Location, EquipmentCategory, Equipment, ProblemType,
    MaintenanceGroup, CoordinatorScope, GroupMembership, TechnicianCompetency,
    Profile, MaintenanceRequest as R, ClassificationHistory, AssignmentHistory,
)
from .services import perform_action, can_view, eligible_technicians

class WorkflowValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        def user(name, role):
            u = User.objects.create_user(name)
            Profile.objects.create(user=u, role=role)
            return u
        cls.student = user('student', Profile.REQUESTER)
        cls.coord = user('coord', Profile.COORDINATOR)
        cls.other = user('othercoord', Profile.COORDINATOR)
        cls.tech = user('tech', Profile.TECHNICIAN)
        cls.tech2 = user('tech2', Profile.TECHNICIAN)
        cls.admin = user('admin', Profile.ADMIN)
        unit = AcademyUnit.objects.create(name='Academy')
        loc = Location.objects.create(unit=unit, room='204')
        cls.cat = EquipmentCategory.objects.create(name='Computer')
        cls.hardware = ProblemType.objects.create(name='Hardware fault')
        cls.electrical = ProblemType.objects.create(name='Electrical fault')
        cls.asset = Equipment.objects.create(category=cls.cat, location=loc,
                    asset_tag='LIAT-PC-204', name='Lab desktop computer')
        cls.it = MaintenanceGroup.objects.create(name='IT Maintenance')
        cls.fac = MaintenanceGroup.objects.create(name='Facilities Maintenance')
        CoordinatorScope.objects.create(coordinator=cls.coord, group=cls.it)
        CoordinatorScope.objects.create(coordinator=cls.other, group=cls.fac)
        for t in (cls.tech, cls.tech2):
            GroupMembership.objects.create(technician=t, group=cls.it)
            TechnicianCompetency.objects.create(technician=t, category=cls.cat, problem_type=cls.hardware)
    def make_request(self, problem=None, title='Computer does not start', priority='medium'):
        r=R.objects.create(equipment=self.asset, reporter=self.student, problem_type=problem or self.electrical,
                          title=title, description='Not starting', priority=priority)
        return r
    def reviewed(self, problem=None):
        r=self.make_request(problem)
        perform_action(r.pk,self.coord,'review')
        r.refresh_from_db()
        return r
    def assign(self,r):
        return perform_action(r.pk,self.coord,'assign',group=self.it,technician=self.tech)
    def test_refinement_preserves_original_and_allows_qualified_assignment(self):
        r=self.reviewed()
        self.assertFalse(eligible_technicians(self.it,self.cat,r.effective_problem_type).exists())
        self.client.force_login(self.coord)
        url=reverse('request_detail',args=[r.pk])
        self.assertContains(self.client.get(url),'No qualified technicians are available')
        self.assertEqual(self.client.post(reverse('request_action',args=[r.pk]),{
            'action':'refine','refined_problem_type':self.hardware.pk,'reason':'Power supply diagnosis'
        }).status_code,302)
        r.refresh_from_db()
        self.assertEqual(r.problem_type,self.electrical)
        self.assertEqual(r.effective_problem_type,self.hardware)
        h=ClassificationHistory.objects.get(request=r)
        self.assertEqual((h.old_problem_type,h.new_problem_type,h.actor),(self.electrical,self.hardware,self.coord))
        self.assertEqual(self.assign(r).status,R.ASSIGNED)
        self.assertContains(self.client.get(url),'Power supply diagnosis')
    def test_forward_unassigned_and_destination_only_controls(self):
        r=self.reviewed()
        self.client.force_login(self.coord)
        response=self.client.post(reverse('request_action',args=[r.pk]),{
            'action':'forward','destination_group':self.fac.pk,'reason':'Facilities review'
        })
        self.assertRedirects(response,reverse('dashboard'))
        r.refresh_from_db()
        self.assertEqual(r.group,self.fac)
        self.assertIsNone(r.technician)
        self.assertFalse(can_view(self.coord,r))
        self.assertTrue(can_view(self.other,r))
        self.assertEqual(AssignmentHistory.objects.get(request=r).new_group,self.fac)
        with self.assertRaises(PermissionDenied):
            perform_action(r.pk,self.coord,'refine',reason='Denied',refined_problem_type=self.hardware)
        perform_action(r.pk,self.other,'release',reason='Return for IT review')
        r.refresh_from_db()
        self.assertIsNone(r.group)
        self.assertTrue(can_view(self.coord,r))
    def test_forward_rejects_unmanaged_group_and_missing_reason(self):
        r=self.reviewed()
        empty=MaintenanceGroup.objects.create(name='No coordinator')
        with self.assertRaises(ValidationError):
            perform_action(r.pk,self.coord,'forward',reason='No owner',destination_group=empty)
        with self.assertRaises(ValidationError):
            perform_action(r.pk,self.coord,'forward',destination_group=self.fac)
        self.assertFalse(AssignmentHistory.objects.filter(request=r).exists())
    def test_refine_requires_authorised_coordinator_reason_and_different_type(self):
        r=self.reviewed()
        for actor in (self.student,self.tech,self.admin):
            with self.assertRaises(PermissionDenied):
                perform_action(r.pk,actor,'refine',reason='Invalid',refined_problem_type=self.hardware)
        for problem,reason in ((self.hardware,''),(self.electrical,'Same')):
            with self.assertRaises(ValidationError):
                perform_action(r.pk,self.coord,'refine',reason=reason,refined_problem_type=problem)
        r.problem_type=self.hardware
        with self.assertRaises(ValidationError):
            r.save()
    def test_refinement_transaction_rolls_back(self):
        r=self.reviewed()
        with patch('core.services.ClassificationHistory.objects.create',side_effect=RuntimeError('audit error')):
            with self.assertRaises(RuntimeError):
                perform_action(r.pk,self.coord,'refine',reason='Diagnosed',refined_problem_type=self.hardware)
        r.refresh_from_db()
        self.assertIsNone(r.refined_problem_type)
    def test_inactive_equipment_post_rejected(self):
        self.asset.active=False
        self.asset.save()
        self.client.force_login(self.student)
        response=self.client.post(reverse('create_request'),{
            'equipment':self.asset.pk,'problem_type':self.hardware.pk,'title':'Inactive asset',
            'description':'Fault','priority':'high'})
        self.assertEqual(response.status_code,200)
        self.assertFalse(R.objects.exists())
    def test_inactive_eligibility_components_block_assignment(self):
        r=self.reviewed(self.hardware)
        for entity in (self.tech, GroupMembership.objects.get(technician=self.tech),
                       TechnicianCompetency.objects.get(technician=self.tech)):
            attr='is_active' if isinstance(entity,User) else 'active'
            setattr(entity,attr,False); entity.save()
            with self.assertRaises(ValidationError):
                self.assign(r)
            setattr(entity,attr,True); entity.save()
        self.assertEqual(self.assign(r).status,R.ASSIGNED)
    def test_release_in_progress_and_completed(self):
        for completed in (False,True):
            r=self.reviewed(self.hardware);self.assign(r)
            perform_action(r.pk,self.tech,'start')
            if completed:perform_action(r.pk,self.tech,'complete',reason='Repair note')
            perform_action(r.pk,self.coord,'release',reason='Different group needed')
            r.refresh_from_db()
            self.assertEqual(r.status,R.UNDER_REVIEW)
            self.assertIsNone(r.technician)
            self.assertTrue(can_view(self.other,r))
    def test_initial_reason_optional_reassignment_reason_mandatory(self):
        r=self.reviewed(self.hardware); self.assign(r)
        self.assertEqual(AssignmentHistory.objects.get(request=r).reason,'')
        with self.assertRaises(ValidationError):
            perform_action(r.pk,self.coord,'assign',group=self.it,technician=self.tech2)
        perform_action(r.pk,self.coord,'release',reason='Transfer')
        with self.assertRaises(ValidationError):
            self.assign(r)
    def test_dashboard_metrics_sort_and_clickable_title(self):
        now=timezone.now()
        late=self.make_request(self.hardware,'Late low','low')
        high=self.make_request(self.hardware,'High future','high')
        low=self.make_request(self.hardware,'Low future','low')
        rejected=self.make_request(self.hardware,'Rejected','high')
        R.objects.filter(pk=late.pk).update(due_at=now-timedelta(days=1))
        R.objects.filter(pk=high.pk).update(due_at=now+timedelta(days=2))
        R.objects.filter(pk=low.pk).update(due_at=now+timedelta(days=1))
        # Keep rejected visible to requester; group it for coordinator scope.
        R.objects.filter(pk=rejected.pk).update(status=R.REJECTED,group=self.it)
        self.client.force_login(self.coord)
        response=self.client.get(reverse('dashboard'))
        self.assertEqual(list(response.context['requests'].values_list('pk',flat=True)),[late.pk,high.pk,low.pk,rejected.pk])
        self.assertEqual(response.context['metrics'],dict(total=4,review=3,active=0,finished=0,rejected=1,overdue=1))
        self.assertContains(response,'Overdue')
        self.assertContains(response,reverse('request_detail',args=[late.pk]))
        self.assertContains(response,'Deadline')
        alternate=self.client.get(reverse('dashboard'),{'sort':'deadline'})
        self.assertEqual(list(alternate.context['requests'].values_list('pk',flat=True)),[late.pk,low.pk,high.pk,rejected.pk])
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse('dashboard')).context['metrics']['rejected'],1)
