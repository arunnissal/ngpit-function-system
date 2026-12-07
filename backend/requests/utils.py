from django.db.models import Q
from .models import FunctionRequest


def get_overlapping_venue_requests(
    start_date,
    end_date,
    time_from,
    time_to,
    venue=None,
    statuses=None,
    exclude_statuses=None,
    exclude_req_id=None,
):
    """
    Shared SQL overlap query for hall availability and double-booking checks.
    Treats a NULL end_date on single-day requests as equal to start_date.
    """
    if not start_date or not time_from or not time_to:
        return FunctionRequest.objects.none()

    effective_end = end_date or start_date

    qs = FunctionRequest.objects.filter(
        start_date__lte=effective_end,
        time_from__lt=time_to,
        time_to__gt=time_from,
    ).filter(
        Q(end_date__gte=start_date) | Q(end_date__isnull=True, start_date__gte=start_date)
    )

    if venue is not None:
        qs = qs.filter(venue=venue)
    else:
        qs = qs.filter(venue__isnull=False)

    if statuses is not None:
        qs = qs.filter(status__in=statuses)
    if exclude_statuses is not None:
        qs = qs.exclude(status__in=exclude_statuses)
    if exclude_req_id:
        qs = qs.exclude(id=exclude_req_id)

    return qs


def check_double_booking(venue, start_date, end_date, time_from, time_to, exclude_req_id=None):
    """
    Checks if there is an existing APPROVED request overlapping with the given venue, date range, and time range.
    """
    if not venue or not start_date or not time_from or not time_to:
        return False

    return get_overlapping_venue_requests(
        start_date=start_date,
        end_date=end_date or start_date,
        time_from=time_from,
        time_to=time_to,
        venue=venue,
        statuses=['APPROVED'],
        exclude_req_id=exclude_req_id,
    ).exists()
