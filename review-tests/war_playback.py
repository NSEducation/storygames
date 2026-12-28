"""Check eight seconds of playback in the World War One galleries."""
import hashlib


# Stored frame count and SHA-256 of all 160 original composited RGBA frames.
# The Springhill street (201) and receiving tent (321) need the full eight seconds.
RECORDINGS = {
    57: (80, '9fab6e902cefa341691c6063c6ab752055d500861d7db58abd3671028c6d6093'),
    201: (160, '496ca6dbfad49263ba42b8b938a7cea08582cec9b196ff90982618bb2ae47f64'),
    203: (80, 'af9d761826bb3a58fa211396ce41af101b00faca0949169b76b3d2648beeb792'),
    321: (160, 'c88293931f6c44824b395c209de72e1b527667830766acaa5330223ec08acae1'),
    401: (80, 'd19dd15355750da9e0816d3f5e89abb295ab52dc1860a6ccdb8e13aac3d54650'),
    419: (80, '9d1254f655f5e2ee927570c91e3a49fba5944350bdd842aec349474399beab2e'),
}


def recording_frames(scene, clip):
    count, fingerprint = RECORDINGS[scene]
    assert clip.n_frames == count and clip.info['loop'] == 0, scene
    playback = hashlib.sha256()
    for frame in range(160):
        index = frame % count
        clip.seek(index)
        rgba = clip.convert('RGBA')
        assert clip.info['timestamp'] == 50 * index and clip.info['duration'] == 50, (scene, frame)
        playback.update(rgba.tobytes())
        yield frame, rgba.convert('RGB')
    assert playback.hexdigest() == fingerprint, scene
