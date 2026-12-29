import pytest
from tools.import_chesscog import annotation


def test_viewpoint_changes_square_names_and_disagreement_is_rejected():
    label = dict(fen="4k3/8/8/8/4P3/8/8/4K3", white_turn=True,
                 corners=[[8,9],[8,1],[1,2],[0,10]],
                 pieces=[dict(square=s,piece=p) for s,p in [("e8","k"),("e1","K"),("e4","P")]])
    corners = annotation(label)
    assert corners["a8"] == [1,2] and corners["a1"] == [0,10]
    label["white_turn"] = False
    assert annotation(label)["h1"] == corners["a8"]
    label["pieces"].pop()
    with pytest.raises(ValueError, match="disagree"):
        annotation(label)
