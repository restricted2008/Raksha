def format_sos_sms(user_name: str, location_zone: str) -> str:
    """
    Format SOS SMS alert message.
    Fits within 160 characters for basic phones.
    """
    msg = (f"[RAKSHA SOS] {user_name} needs help - {location_zone}. "
           f"Call them immediately. This is an automated emergency alert.")
    return msg[:160]


def paginate_query(query, page: int, per_page: int) -> dict:
    """
    Paginate a SQLAlchemy query.
    Returns dict with items, total, pages, current_page.
    """
    per_page = min(per_page, 100)  # Cap at 100
    page = max(page, 1)

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        'items': [item.to_dict() for item in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'per_page': per_page,
        'has_next': pagination.has_next,
        'has_prev': pagination.has_prev,
    }
