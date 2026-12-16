
from django import forms
from django.contrib.auth.models import User
from django.utils import timezone

from .models import MaintenanceRequest, Equipment, MaintenanceGroup, Profile
from .services import (
    allowed_actions,
    eligible_technicians,
    role,
    scope_groups,
)


class RequestForm(forms.ModelForm):
    class Meta:
        model = MaintenanceRequest
        fields = [
            'equipment',
            'problem_type',
            'title',
            'description',
            'priority',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['equipment'].queryset = Equipment.objects.filter(
            active=True
        )


class ActionForm(forms.Form):
    action = forms.ChoiceField(
        choices=[],
        label='Action',
    )

    group = forms.ModelChoiceField(
        queryset=MaintenanceGroup.objects.none(),
        required=False,
        label='Maintenance group',
    )

    technician = forms.ModelChoiceField(
        queryset=User.objects.none(),
        required=False,
        label='Eligible technician',
    )

    due_at = forms.DateTimeField(
        required=False,
        label='Due date (local time)',
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={'type': 'datetime-local'},
        ),
        help_text=(
            'For Set or update due date: choose a future date/time, '
            'or leave blank to clear the deadline.'
        ),
    )

    reason = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        required=False,
        help_text=(
            'Required for assignment, reassignment, release to shared '
            'intake, rejection, completion, return and due-date changes.'
        ),
    )

    def __init__(self, *args, user, item, **kwargs):
        super().__init__(*args, **kwargs)

        self.item = item

        # Only show actions permitted for this user's role
        # and the current request status.
        self.fields['action'].choices = allowed_actions(user, item)

        if not self.is_bound and item.due_at:
            self.initial.setdefault('due_at', item.due_at)

        if role(user) != Profile.COORDINATOR:
            return

        groups = MaintenanceGroup.objects.filter(
            pk__in=scope_groups(user)
        ).order_by('name')

        self.fields['group'].queryset = groups

        # Show eligible technicians from the coordinator's groups.
        # The service performs the final eligibility check.
        self.fields['technician'].queryset = User.objects.filter(
            is_active=True,
            liat_profile__role=Profile.TECHNICIAN,
            maintenance_memberships__group__in=groups,
            maintenance_memberships__active=True,
            competencies__category=item.equipment.category,
            competencies__problem_type=item.problem_type,
            competencies__active=True,
        ).distinct().order_by('username')

        if (
            not self.is_bound
            and item.group_id
            and groups.filter(pk=item.group_id).exists()
        ):
            self.initial.setdefault('group', item.group_id)

            if item.technician_id:
                self.initial.setdefault(
                    'technician',
                    item.technician_id,
                )

    def clean(self):
        data = super().clean()
        action = data.get('action')
        reason = (data.get('reason') or '').strip()

        # A reason is mandatory for actions that require
        # an explanation or audit trail.
        reason_required_actions = {
            'assign',
            'release',
            'complete',
            'return',
            'reject',
            'set_due',
        }

        if action in reason_required_actions and not reason:
            self.add_error(
                'reason',
                'A reason or explanation is required for this action.',
            )

        if action == 'set_due':
            if data.get('due_at') and data['due_at'] <= timezone.now():
                self.add_error(
                    'due_at',
                    'The due date must be in the future.',
                )

        if action == 'assign':
            if not data.get('group'):
                self.add_error(
                    'group',
                    'Choose a maintenance group.',
                )

            if not data.get('technician'):
                self.add_error(
                    'technician',
                    'Choose an eligible technician.',
                )

            if data.get('group') and data.get('technician'):
                group = data['group']
                technician = data['technician']

                # Immediate form feedback.
                # The service checks eligibility again
                # inside the database transaction.
                if not eligible_technicians(
                    group,
                    self.item.equipment.category,
                    self.item.problem_type,
                ).filter(pk=technician.pk).exists():
                    self.add_error(
                        'technician',
                        'This technician is not eligible for the selected group.',
                    )

        # Release does not require selecting another
        # group or technician. The request returns
        # to shared intake for reassignment.
        if action == 'release':
            data['group'] = None
            data['technician'] = None

        return data
