REQUIRED_LANDMARKS = (
    0, 7, 8,
    11, 12, 13, 14, 15, 16,
    23, 24, 25, 26, 27, 28,
)


def assess_landmarks(landmarks, visibility_threshold=0.5):
    if not landmarks:
        return {
            "detected": False,
            "full_body": False,
            "fit": False,
            "center_x": None,
            "center_y": None,
        }

    points = []
    for index in REQUIRED_LANDMARKS:
        if index >= len(landmarks):
            continue
        landmark = landmarks[index]
        visibility = getattr(landmark, "visibility", 1.0)
        if visibility is None:
            visibility = 0.0
        points.append((landmark.x, landmark.y, visibility))

    nose_visible = (
        len(landmarks) > 0
        and getattr(landmarks[0], "visibility", 1.0) >= visibility_threshold
    )
    visible = len(points) == len(REQUIRED_LANDMARKS) and all(
        point[2] >= visibility_threshold for point in points
    )

    if points:
        min_x = min(point[0] for point in points)
        max_x = max(point[0] for point in points)
        min_y = min(point[1] for point in points)
        max_y = max(point[1] for point in points)
        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0
    else:
        min_x = max_x = min_y = max_y = center_x = center_y = None

    inside_frame = bool(points) and all(
        0.0 <= point[0] <= 1.0 and 0.0 <= point[1] <= 1.0
        for point in points
    )
    full_body = visible and inside_frame
    fit = (
        full_body
        and min_x >= 0.04
        and max_x <= 0.96
        and min_y >= 0.10
        and max_y <= 0.94
    )

    return {
        "detected": nose_visible,
        "full_body": full_body,
        "fit": fit,
        "center_x": center_x,
        "center_y": center_y,
        "top_margin": min_y,
        "bottom_margin": 1.0 - max_y,
        "left_margin": min_x,
        "right_margin": 1.0 - max_x,
    }