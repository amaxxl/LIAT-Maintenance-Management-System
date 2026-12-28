"""Role-scoped pages, business-action endpoint, and basic maintenance reports."""
from datetime import date
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Count, Case, When, Value, IntegerField, F
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import MaintenanceRequest as R, MaintenanceGroup, Equipment, Profile
from .forms import RequestForm, ActionForm
from .services import role, can_view, perform_action, visible_requests, allowed_actions, eligible_technicians, scope_groups


def request_list_for(user):
    return visible_requests(user).select_related('equipment', 'technician', 'group', 'reporter').order_by('-created_at')


def filtered_requests(request, queryset):
    status = request.GET.get('status', '')
    priority = request.GET.get('priority', '')
    group = request.GET.get('group', '')
    equipment = request.GET.get('equipment', '')
    search = request.GET.get('q', '').strip()[:100]
    if status in dict(R.STATUSES):
        queryset = queryset.filter(status=status)
    if priority in ('low', 'medium', 'high'):
        queryset = queryset.filter(priority=priority)
    if group.isdigit():
        queryset = queryset.filter(group_id=int(group))
    if equipment.isdigit():
        queryset = queryset.filter(equipment_id=int(equipment))
    # Submission date is independent of the optional due date/overdue filter.
    # Invalid date strings are ignored; the HTML form accepts ISO dates.
    for param, lookup in (('date_from', 'created_at__date__gte'),
                          ('date_to', 'created_at__date__lte')):
        raw_value = request.GET.get(param, '')
        try:
            selected_date = date.fromisoformat(raw_value)
        except (TypeError, ValueError):
            continue
        queryset = queryset.filter(**{lookup: selected_date})
    if search:
        queryset = queryset.filter(Q(title__icontains=search) |
                                   Q(equipment__asset_tag__icontains=search) |
                                   Q(description__icontains=search))
    overdue = request.GET.get('overdue', '')
    if overdue == '1':
        queryset = queryset.filter(due_at__lt=timezone.now()).exclude(
            status__in=[R.COMPLETED, R.CLOSED, R.REJECTED])
    return queryset


@login_required
def dashboard(request):
    user_role = role(request.user)
    # Build dropdown choices from the unfiltered, role-scoped queryset.
    # A requester or technician must not discover other people's equipment.
    visible = request_list_for(request.user)
    groups = MaintenanceGroup.objects.filter(
        pk__in=visible.exclude(group__isnull=True).values('group_id')
    ).order_by('name')
    equipment_choices = Equipment.objects.filter(
        pk__in=visible.values('equipment_id')
    ).order_by('asset_tag')
    qs = filtered_requests(request, visible)
    finished = [R.COMPLETED, R.CLOSED, R.REJECTED]
    overdue_filter = Q(due_at__lt=timezone.now()) & ~Q(status__in=finished)
    qs = qs.annotate(
        finished_rank=Case(When(status__in=finished, then=Value(1)), default=Value(0), output_field=IntegerField()),
        overdue_rank=Case(When(overdue_filter, then=Value(0)), default=Value(1), output_field=IntegerField()),
        priority_rank=Case(When(priority='high', then=Value(0)), When(priority='medium', then=Value(1)), default=Value(2), output_field=IntegerField()),
    )
    sort_options = {
        'urgent': ('overdue_rank', 'priority_rank', F('due_at').asc(nulls_last=True), '-created_at'),
        'newest': ('-created_at',),
        'oldest': ('created_at',),
        'deadline': (F('due_at').asc(nulls_last=True), 'priority_rank', '-created_at'),
        'priority': ('priority_rank', F('due_at').asc(nulls_last=True), '-created_at'),
    }
    selected_sort = request.GET.get('sort')
    if selected_sort not in sort_options:
        selected_sort = 'urgent' if user_role in (Profile.COORDINATOR, Profile.TECHNICIAN) else 'newest'
    qs = qs.order_by('finished_rank', *sort_options[selected_sort], 'pk')
    counts = dict(qs.order_by().values_list('status').annotate(n=Count('id')))
    metrics = dict(total=sum(counts.values()), review=counts.get(R.SUBMITTED, 0)+counts.get(R.UNDER_REVIEW, 0),
        active=counts.get(R.ASSIGNED, 0)+counts.get(R.IN_PROGRESS, 0),
        finished=counts.get(R.COMPLETED, 0)+counts.get(R.CLOSED, 0),
        rejected=counts.get(R.REJECTED, 0), overdue=qs.filter(overdue_filter).count())
    return render(request, 'core/dashboard.html', {
        'requests': qs, 'role': user_role, 'statuses': R.STATUSES, 'metrics': metrics, 'selected_sort': selected_sort,
        'groups': groups, 'equipment_choices': equipment_choices, 'filters': request.GET,
        'priority_options': [('low', 'Low'), ('medium', 'Medium'), ('high', 'High')],
        'can_report': user_role == Profile.REQUESTER,
        'can_see_reports': user_role in (Profile.ADMIN, Profile.COORDINATOR),
    })


@login_required
def create_request(request):
    if role(request.user) != Profile.REQUESTER:
        raise PermissionDenied('Only student/employee requesters may report faults')
    form = RequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        obj = form.save(commit=False)
        obj.reporter = request.user
        obj.save()
        messages.success(request, 'Fault submitted successfully. An intake coordinator will review it.')
        return redirect('request_detail', pk=obj.pk)
    return render(request, 'core/new.html', {'form': form})


def action_form_context(user, item, data=None):
    actions = allowed_actions(user, item)
    if not actions:
        return {'action_form': None, 'eligible_by_group': {}}
    form = ActionForm(data, user=user, item=item) if data is not None else ActionForm(user=user, item=item)
    eligible = {}
    if role(user) == Profile.COORDINATOR:
        for group in form.fields['group'].queryset:
            eligible[str(group.pk)] = list(eligible_technicians(
                group, item.equipment.category, item.effective_problem_type
            ).values_list('id', flat=True))
    return {'action_form': form, 'eligible_by_group': eligible,
            'no_eligible': any(a[0]=='assign' for a in actions) and not any(eligible.values())}


@login_required
def request_detail(request, pk):
    obj = get_object_or_404(R.objects.select_related(
        'equipment__location__unit', 'group', 'technician', 'reporter', 'problem_type', 'refined_problem_type'
    ).prefetch_related('status_history__actor', 'assignment_history', 'work_logs__author', 'due_date_history__actor', 'classification_history__actor', 'classification_history__old_problem_type', 'classification_history__new_problem_type'), pk=pk)
    if not can_view(request.user, obj):
        raise PermissionDenied('This request is not visible to your role')
    context = {'item': obj, 'role': role(request.user)}
    context.update(action_form_context(request.user, obj))
    return render(request, 'core/detail.html', context)


@login_required
def request_action(request, pk):
    if request.method != 'POST':
        raise PermissionDenied('POST required')
    obj = get_object_or_404(R, pk=pk)
    if not can_view(request.user, obj):
        raise PermissionDenied('This request is not visible to your role')
    if not allowed_actions(request.user, obj):
        raise PermissionDenied('No work actions allowed for this user')
    form = ActionForm(request.POST, user=request.user, item=obj)
    if not form.is_valid():
        for field, errors in form.errors.items():
            messages.error(request, f'{field}: {", ".join(errors)}')
        return redirect('request_detail', pk=pk)
    action = form.cleaned_data
    try:
        updated = perform_action(
            pk, request.user, action['action'], action['reason'],
            action.get('group'), action.get('technician'), due_at=action.get('due_at'),
            refined_problem_type=action.get('refined_problem_type'), destination_group=action.get('destination_group'),
        )
        messages.success(request, 'Maintenance request updated successfully.')
        if not can_view(request.user, updated):
            return redirect('dashboard')
    except (ValidationError, PermissionDenied) as exc:
        messages.error(request, '; '.join(exc.messages) if isinstance(exc, ValidationError) else str(exc))
    return redirect('request_detail', pk=pk)


@login_required
def reports(request):
    """All numbers are scoped to the viewer's authorised requests."""
    current_role = role(request.user)
    if current_role not in (Profile.COORDINATOR, Profile.ADMIN):
        raise PermissionDenied('Maintenance reports are limited to coordinators and administrators')
    qs = visible_requests(request.user)
    counts = {status: n for status, n in qs.values_list('status').annotate(n=Count('id'))}
    status_rows = [(label, counts.get(value, 0)) for value, label in R.STATUSES]
    overdue_count = qs.filter(due_at__lt=timezone.now()).exclude(
        status__in=[R.COMPLETED, R.CLOSED, R.REJECTED]).count()
    workload = list(qs.exclude(group__isnull=True).exclude(
        status__in=[R.CLOSED, R.REJECTED]
    ).values('group__name').annotate(total=Count('id')).order_by('group__name'))
    return render(request, 'core/reports.html', {
        'status_rows': status_rows, 'total': qs.count(), 'overdue': overdue_count,
        'completed': counts.get(R.COMPLETED, 0) + counts.get(R.CLOSED, 0),
        'workload': workload,
    })
