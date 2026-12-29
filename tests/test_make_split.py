import pytest

from tools.make_split import check


def sample(sample_id, split, digest, group="game", kind="synthetic"):
    return dict(sample_id=sample_id, source="source", kind=kind,
                original_split=split, split=split, game_group=group,
                sha256=digest, placement="4k3/8/8/8/4P3/8/8/4K3")


def test_related_games_and_duplicate_images_cannot_cross_splits():
    with pytest.raises(ValueError, match="Related game"):
        check([sample("a", "train", "1", "same"), sample("b", "val", "2", "same")])
    with pytest.raises(ValueError, match="Duplicate image"):
        check([sample("a", "train", "1"), sample("b", "test", "1", "other")])
    row = sample("a", "train", "1")
    row["split"] = "val"
    with pytest.raises(ValueError, match="Synthetic split"):
        check([row])


def test_two_physical_replays_remain_in_one_partition():
    rows = [sample("a", "train", "1", "same", "physical"),
            sample("b", "train", "2", "same", "physical")]
    assert check(rows)["samples"]["train"] == 2


def test_deterministic_crop_key_and_rebuild(tmp_path, monkeypatch):
    import cv2
    import numpy as np
    import hashlib
    from tools import crop_cache
    monkeypatch.setattr(crop_cache, 'ROOT', tmp_path / 'cache')
    image = np.full((80,80,3), 180, np.uint8)
    image[0:10,0:10] = 15
    path = tmp_path / 'board.png'
    cv2.imwrite(str(path),image)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    corners = {'a8':[0,0],'h8':[79,0],'h1':[79,79],'a1':[0,79]}
    first, digest = crop_cache.crop(path,sha,corners,'a8',size=32)
    first.unlink()
    second,again = crop_cache.crop(path,sha,corners,'a8',size=32)
    assert first == second and digest == again
