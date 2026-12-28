from django import forms
from django.contrib.auth.models import User
from django.utils import timezone
from .models import MaintenanceRequest, Equipment, MaintenanceGroup, Profile, ProblemType
from .services import allowed_actions, eligible_technicians, role, scope_groups


class RequestForm(forms.ModelForm):
    class Meta:
        model = MaintenanceRequest
        fields = ['equipment', 'problem_type', 'title', 'description', 'priority']
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['equipment'].queryset = Equipment.objects.filter(active=True)


class ActionForm(forms.Form):
    action = forms.ChoiceField(choices=[], label='Action')
    group = forms.ModelChoiceField(queryset=MaintenanceGroup.objects.none(), required=False,
                                    label='Maintenance group')
    technician = forms.ModelChoiceField(queryset=User.objects.none(), required=False,
                                         label='Eligible technician')
    refined_problem_type = forms.ModelChoiceField(queryset=ProblemType.objects.all().order_by('name'),
                                                    required=False, label='Refined problem type')
    destination_group = forms.ModelChoiceField(queryset=MaintenanceGroup.objects.none(),
                                                required=False, label='Destination maintenance group')
    due_at = forms.DateTimeField(
        required=False,
        label='Due date (local time)',
        input_formats=['%Y-%m-%dT%H:%M'],
        widget=forms.DateTimeInput(format='%Y-%m-%dT%H:%M', attrs={'type': 'datetime-local'}),
        help_text='For Set or update due date: choose a future date/time, or leave blank to clear the deadline.',
    )
    reason = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), required=False,
                             help_text='Optional for first assignment; required for reassignment, classification, forwarding, rejection, completion, return, deadline changes and release.')

    def __init__(self, *args, user, item, **kwargs):
        super().__init__(*args, **kwargs)
        self.item = item
        self.fields['action'].choices = allowed_actions(user, item)
        if not self.is_bound and item.due_at:
            self.initial.setdefault('due_at', item.due_at)
        if role(user) != Profile.COORDINATOR:
            return
        groups = MaintenanceGroup.objects.filter(pk__in=scope_groups(user)).order_by('name')
        self.fields['group'].queryset = groups
        self.fields['destination_group'].queryset = MaintenanceGroup.objects.filter(
            coordinatorscope__coordinator__is_active=True,
            coordinatorscope__coordinator__liat_profile__role=Profile.COORDINATOR,
        ).exclude(pk=item.group_id).distinct().order_by('name')
        # The union allows a group change without typed IDs; the workflow service
        # still checks the exact group/competence combination on every POST.
        self.fields['technician'].queryset = User.objects.filter(
            is_active=True,
            liat_profile__role=Profile.TECHNICIAN,
            maintenance_memberships__group__in=groups,
            maintenance_memberships__active=True,
            competencies__category=item.equipment.category,
            competencies__problem_type=item.effective_problem_type,
            competencies__active=True,
        ).distinct().order_by('username')
        if not self.is_bound and item.group_id and groups.filter(pk=item.group_id).exists():
            self.initial.setdefault('group', item.group_id)
            if item.technician_id:
                self.initial.setdefault('technician', item.technician_id)

    def clean(self):
        data = super().clean()
        action = data.get('action')
        reason_required = action in ('release', 'complete', 'return', 'reject')
        if action == 'assign':
            reason_required = (self.item.status != MaintenanceRequest.UNDER_REVIEW or
                               self.item.assignment_history.filter(new_technician__isnull=False).exists())
        if reason_required and not (data.get('reason') or '').strip():
            self.add_error('reason', 'A reason or explanation is required for this action.')
        if data.get('action') == 'set_due':
            if not (data.get('reason') or '').strip():
                self.add_error('reason', 'Explain the deadline change.')
            if data.get('due_at') and data['due_at'] <= timezone.now():
                self.add_error('due_at', 'The due date must be in the future.')
        if data.get('action') in ('refine', 'forward'):
            field = 'refined_problem_type' if data['action'] == 'refine' else 'destination_group'
            if not data.get(field):
                self.add_error(field, 'Select an option.')
            if not (data.get('reason') or '').strip():
                self.add_error('reason', 'Explain the decision.')
        if data.get('action') == 'assign':
            if not data.get('group'):
                self.add_error('group', 'Choose a maintenance group.')
            if not data.get('technician'):
                self.add_error('technician', 'No qualified technicians are available for this equipment category and fault type.' if not self.fields['technician'].queryset.exists() else 'Choose an eligible technician.')
            if data.get('group') and data.get('technician'):
                group, technician = data['group'], data['technician']
                # This duplication is purposeful: immediate form feedback plus
                # authoritative validation again in the transaction service.
                if not eligible_technicians(group, self.item.equipment.category, self.item.effective_problem_type).filter(pk=technician.pk).exists():
                    self.add_error('technician', 'This technician is not eligible for the selected group.')
        if action == 'release':
            data['group'] = None
            data['technician'] = None
        return data
