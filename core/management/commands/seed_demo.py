"""Create repeatable, fictional local demonstration data for LIAT.

Run only for a local development/demo database. Never use on production data.
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import (
    AcademyUnit, Location, EquipmentCategory, ProblemType, Equipment,
    MaintenanceGroup, Profile, GroupMembership, CoordinatorScope,
    TechnicianCompetency, MaintenanceRequest, DueDateHistory,
)
from core.services import perform_action

DEMO_PASSWORD = 'DemoPass123!'


class Command(BaseCommand):
    help = 'Create safe, repeatable fictional LIAT demo accounts and maintenance data.'

    @transaction.atomic
    def handle(self, *args, **options):
        def user(name, role, account_type='employee', unit=None):
            account, created = User.objects.get_or_create(username=name, defaults={
                'is_active': True, 'email': f'{name}@example.invalid',
            })
            if created:
                account.set_password(DEMO_PASSWORD)
                account.save(update_fields=['password'])
            profile, _ = Profile.objects.get_or_create(user=account, defaults={
                'role': role, 'account_type': account_type, 'unit': unit,
            })
            # Respect existing roles and passwords; save() synchronises Django admin flags.
            profile.save()
            return account

        def membership(who, group):
            GroupMembership.objects.get_or_create(
                technician=who, group=group, defaults={'active': True}
            )

        def competence(who, category, issue):
            TechnicianCompetency.objects.get_or_create(
                technician=who, category=category, problem_type=issue,
                defaults={'active': True},
            )

        def location(unit, room):
            loc, _ = Location.objects.get_or_create(
                building='LIAT Main Building', room=room,
                defaults={'unit': unit},
            )
            return loc

        def equipment(tag, label, category, loc):
            item, _ = Equipment.objects.get_or_create(asset_tag=tag, defaults={
                'name': label, 'category': category, 'location': loc, 'active': True,
            })
            return item

        units = {}
        for name in ('Information Technology', 'Teaching Laboratories', 'Administration'):
            units[name], _ = AcademyUnit.objects.get_or_create(name=name)
        locs = {
            'Lab 204': location(units['Teaching Laboratories'], 'Lab 204'),
            'Lab 205': location(units['Teaching Laboratories'], 'Lab 205'),
            'Lab 206': location(units['Teaching Laboratories'], 'Lab 206'),
            'Office 301': location(units['Administration'], 'Office 301'),
            'IT Office 110': location(units['Information Technology'], 'IT Office 110'),
            'Seminar 208': location(units['Teaching Laboratories'], 'Seminar 208'),
            'Corridor A': location(units['Administration'], 'Corridor A'),
        }
        cats = {}
        for name in ('Computer', 'Projector', 'Network Equipment', 'Printer', 'Furniture', 'Lighting'):
            cats[name], _ = EquipmentCategory.objects.get_or_create(name=name)
        issues = {}
        for name in ('Hardware fault', 'Display problem', 'Network connectivity issue',
                     'Printing failure', 'Furniture damage', 'Electrical fault'):
            issues[name], _ = ProblemType.objects.get_or_create(name=name)
        items = {
            'computer': equipment('LIAT-PC-204', 'Lab desktop computer', cats['Computer'], locs['Lab 204']),
            'projector': equipment('LIAT-PROJ-205', 'Classroom projector', cats['Projector'], locs['Lab 205']),
            'router': equipment('LIAT-NET-206', 'Laboratory network router', cats['Network Equipment'], locs['Lab 206']),
            'printer': equipment('LIAT-PRINT-301', 'Administration printer', cats['Printer'], locs['Office 301']),
            'chair': equipment('LIAT-CHAIR-204', 'Laboratory chair', cats['Furniture'], locs['Lab 204']),
            'officepc': equipment('LIAT-PC-110', 'IT office workstation', cats['Computer'], locs['IT Office 110']),
            'seminarprojector': equipment('LIAT-PROJ-208', 'Seminar projector', cats['Projector'], locs['Seminar 208']),
            'seminarchair': equipment('LIAT-CHAIR-208', 'Seminar chair', cats['Furniture'], locs['Seminar 208']),
            'light': equipment('LIAT-LIGHT-A', 'Corridor ceiling light', cats['Lighting'], locs['Corridor A']),
        }
        it, _ = MaintenanceGroup.objects.get_or_create(name='IT Maintenance')
        facilities, _ = MaintenanceGroup.objects.get_or_create(name='Facilities Maintenance')

        admin = user('admin1', Profile.ADMIN)
        coordinator1 = user('coordinator1', Profile.COORDINATOR)
        coordinator2 = user('coordinator2', Profile.COORDINATOR)
        technician1 = user('technician1', Profile.TECHNICIAN)
        technician2 = user('technician2', Profile.TECHNICIAN)
        technician3 = user('technician3', Profile.TECHNICIAN)
        student = user('student1', Profile.REQUESTER, 'student', units['Teaching Laboratories'])
        employee1 = user('employee1', Profile.REQUESTER, 'employee', units['Administration'])
        employee2 = user('employee2', Profile.REQUESTER, 'employee', units['Administration'])
        CoordinatorScope.objects.get_or_create(coordinator=coordinator1, group=it)
        CoordinatorScope.objects.get_or_create(coordinator=coordinator2, group=facilities)
        for who in (technician1, technician2):
            membership(who, it)
        membership(technician3, facilities)
        for who in (technician1, technician2):
            competence(who, cats['Projector'], issues['Display problem'])
            competence(who, cats['Computer'], issues['Hardware fault'])
            competence(who, cats['Network Equipment'], issues['Network connectivity issue'])
            competence(who, cats['Printer'], issues['Printing failure'])
        competence(technician3, cats['Furniture'], issues['Furniture damage'])
        competence(technician3, cats['Lighting'], issues['Electrical fault'])

        # All examples are fictional. Status changes use the same permission-checked
        # service functions as real users, generating genuine history records.
        examples = [
            ('Lab computer does not start', 'computer', 'Hardware fault', 'medium', 'submitted', student, None, None,
             'Computer does not start after pressing the power button.'),
            ('Printer produces faded pages', 'printer', 'Printing failure', 'low', 'under_review', employee1, coordinator1, None,
             'Printouts have faded lines despite a full paper tray.'),
            ('Router loses network connection', 'router', 'Network connectivity issue', 'high', 'assigned', student, coordinator1, technician1,
             'Network disconnects repeatedly during laboratory classes.'),
            ('Corridor light remains out', 'light', 'Electrical fault', 'high', 'in_progress', employee2, coordinator2, technician3,
             'Ceiling light has stopped working in the main corridor.'),
            ('Damaged laboratory chair', 'chair', 'Furniture damage', 'medium', 'in_progress', student, coordinator2, technician3,
             'Chair backrest is loose and needs inspection.'),
            ('Projector intermittently loses signal', 'projector', 'Display problem', 'high', 'in_progress', student, coordinator1, technician2,
             'The projector intermittently loses its HDMI signal during lectures.'),
            ('Computer fan makes unusual noise', 'computer', 'Hardware fault', 'medium', 'completed', employee1, coordinator1, technician1,
             'The fan vibrates and the computer becomes unusually loud.'),
            ('Printer paper jam resolved', 'printer', 'Printing failure', 'low', 'closed', employee2, coordinator1, technician2,
             'The printer repeatedly jammed when printing multiple pages.'),
            ('Office workstation freezes after login', 'officepc', 'Hardware fault', 'high', 'assigned', employee1, coordinator1, technician1,
             'The workstation becomes unresponsive after opening the course management application.'),
            ('Seminar projector displays tinted image', 'seminarprojector', 'Display problem', 'medium', 'completed', student, coordinator1, technician2,
             'The image has a green tint when connected to the room laptop.'),
            ('Seminar chair has loose seat', 'seminarchair', 'Furniture damage', 'medium', 'assigned', student, coordinator2, technician3,
             'The seat moves when pressure is applied; the chair has been removed from use.'),
            ('Office printer feeds multiple sheets', 'printer', 'Printing failure', 'medium', 'closed', employee2, coordinator1, technician2,
             'The printer pulls several sheets at once from its main tray.'),
            ('Laboratory computer shuts down under load', 'computer', 'Hardware fault', 'high', 'in_progress', student, coordinator1, technician1,
             'The computer switches off after ten minutes of running a simulation.'),
            ('Router port intermittently fails', 'router', 'Network connectivity issue', 'medium', 'under_review', employee1, coordinator1, None,
             'Workstations connected to port four lose network access intermittently.'),
            ('Duplicate projector fault report', 'projector', 'Display problem', 'low', 'rejected', student, coordinator1, None,
             'Second report of an already registered projector issue.'),
        ]
        new_count = 0
        for label, item, issue, priority, target, reporter, coord, tech, description in examples:
            title = '[LIAT DEMO] ' + label
            existing = MaintenanceRequest.objects.filter(title=title).first()
            if existing:
                continue
            req = MaintenanceRequest.objects.create(
                title=title, description=description, equipment=items[item],
                problem_type=issues[issue], priority=priority, reporter=reporter,
            )
            new_count += 1
            if target == 'submitted':
                continue
            perform_action(req.pk, coord, 'review', reason='Initial maintenance assessment')
            if target == 'under_review':
                continue
            if target == 'rejected':
                perform_action(req.pk, coord, 'reject', reason='Duplicate of an existing open request')
                continue
            group = it if coord == coordinator1 else facilities
            perform_action(req.pk, coord, 'assign', group=group, technician=tech,
                           reason='Selected an available technician with matching competencies')
            if target == 'assigned':
                perform_action(req.pk, coord, 'set_due', reason='Scheduled inspection before the next teaching session', due_at=timezone.now()+timedelta(days=3))
                continue
            perform_action(req.pk, tech, 'start', reason='Started diagnosis and maintenance work')
            if label == 'Corridor light remains out':
                # Record realistic elapsed due-date history rather than abusing
                # the live service rule that only accepts newly set future dates.
                now = timezone.now()
                first_due = now - timedelta(days=4)
                second_due = now - timedelta(days=2)
                DueDateHistory.objects.create(
                    request=req, actor=coord, old_due_at=None,
                    new_due_at=first_due,
                    reason='Maintenance was expected before the scheduled building inspection',
                )
                DueDateHistory.objects.create(
                    request=req, actor=coord, old_due_at=first_due,
                    new_due_at=second_due,
                    reason='Extended the deadline while awaiting a replacement lighting component',
                )
                req.due_at = second_due
                req.save(update_fields=['due_at', 'updated_at'])
            if target == 'in_progress':
                continue
            perform_action(req.pk, tech, 'complete',
                           reason={'Computer fan makes unusual noise':'Removed dust, replaced the worn fan and verified stable temperatures under load.', 'Printer paper jam resolved':'Removed torn paper, cleaned feed rollers and verified ten consecutive prints.', 'Seminar projector displays tinted image':'Replaced the damaged HDMI cable and verified colour accuracy using a test image.', 'Office printer feeds multiple sheets':'Cleaned separation pad and feed rollers; verified single-sheet feeding on a ten-page job.'}.get(label, 'Diagnosed and corrected the reported fault, then verified normal operation.'))
            if target == 'closed':
                perform_action(req.pk, coord, 'close', reason='Verified the completed repair')

        self.stdout.write(self.style.SUCCESS(
            f'LIAT demo setup complete: {new_count} new fictional requests; '
            f'{len(examples)} total predefined scenarios. '
            'New demo accounts use DemoPass123!; existing passwords were preserved.'
        ))
