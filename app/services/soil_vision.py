import colorsys
import numpy as np
from PIL import Image


def analyze_soil_image(image_path, lang='en'):
    """
    Analyze visible soil colour, surface texture, and visual appearance from a soil photo.
    Explicitly states limitations: photographs cannot measure NPK, pH, or subsurface moisture.
    """
    with Image.open(image_path) as img:
        rgb_img = img.convert('RGB').resize((224, 224))
        arr = np.asarray(rgb_img, dtype=np.float32) / 255.0

    # Focus on center 70% to minimize background edges
    h, w, _ = arr.shape
    crop = arr[int(h * 0.15):int(h * 0.85), int(w * 0.15):int(w * 0.85)]
    mean_rgb = crop.mean(axis=(0, 1))
    r, g, b = float(mean_rgb[0]), float(mean_rgb[1]), float(mean_rgb[2])
    hue, sat, val = colorsys.rgb_to_hsv(r, g, b)
    hue_deg = hue * 360.0

    # Surface texture & granularity via local grayscale gradients
    gray = 0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]
    dx = np.abs(np.diff(gray, axis=1)).mean()
    dy = np.abs(np.diff(gray, axis=0)).mean()
    roughness = float((dx + dy) / 2.0)

    # Classify visible soil colour
    if val < 0.28:
        color_en = 'Dark Brown / Black (Humus-rich appearance)'
        color_kn = 'ಕಡು ಕಂದು / ಕಪ್ಪು (ಸಾವಯವ ಅಂಶ ಹೆಚ್ಚಿರುವ ನೋಟ)'
        chars_en = [
            'Dark colour often indicates higher organic matter or black cotton (vertisol) soil.',
            'Typically retains moisture well; monitor drainage during heavy rain.',
        ]
        chars_kn = [
            'ಕಡು ಬಣ್ಣವು ಸಾಮಾನ್ಯವಾಗಿ ಹೆಚ್ಚಿನ ಸಾವಯವ ಪದಾರ್ಥ ಅಥವಾ ಕಪ್ಪು ಮಣ್ಣನ್ನು ಸೂಚಿಸುತ್ತದೆ.',
            'ತೇವಾಂಶವನ್ನು ಚೆನ್ನಾಗಿ ಹಿಡಿದಿಟ್ಟುಕೊಳ್ಳುತ್ತದೆ; ಭಾರೀ ಮಳೆಯಲ್ಲಿ ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಗಮನಿಸಿ.',
        ]
    elif r > g * 1.22 and r > b * 1.35 and hue_deg < 45:
        color_en = 'Red / Reddish-Brown (Iron-oxide rich appearance)'
        color_kn = 'ಕೆಂಪು / ಕೆಂಪು-ಕಂದು (ಕಬ್ಬಿಣಾಂಶ ಹೆಚ್ಚಿರುವ ನೋಟ)'
        chars_en = [
            'Reddish tone is characteristic of iron-rich red or lateritic soils.',
            'Often well-drained; organic compost can help improve nutrient retention.',
        ]
        chars_kn = [
            'ಕೆಂಪು ಬಣ್ಣವು ಕಬ್ಬಿಣಾಂಶಯುಕ್ತ ಕೆಂಪು ಅಥವಾ ಲ್ಯಾಟರೈಟ್ ಮಣ್ಣಿನ ಲಕ್ಷಣವಾಗಿದೆ.',
            'ಸಾಮಾನ್ಯವಾಗಿ ಉತ್ತಮ ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಇರುತ್ತದೆ; ಸಾವಯವ ಗೊಬ್ಬರ ಪೋಷಕಾಂಶ ಹಿಡಿದಿಡಲು ಸಹಾಯಕ.',
        ]
    elif sat < 0.16 and val >= 0.45:
        color_en = 'Light Gray / Pale Alluvial appearance'
        color_kn = 'ತಿಳಿ ಬೂದು / ಮೆಕ್ಕಲು ಮಣ್ಣಿನ ನೋಟ'
        chars_en = [
            'Pale or grayish tone may indicate low organic matter, calcareous soil, or periodic waterlogging.',
            'Check drainage and consider adding organic matter.',
        ]
        chars_kn = [
            'ತಿಳಿ ಅಥವಾ ಬೂದು ಬಣ್ಣವು ಕಡಿಮೆ ಸಾವಯವ ಪದಾರ್ಥ ಅಥವಾ ನೀರು ನಿಲ್ಲುವಿಕೆಯನ್ನು ಸೂಚಿಸಬಹುದು.',
            'ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ಪರಿಶೀಲಿಸಿ ಮತ್ತು ಸಾವಯವ ಗೊಬ್ಬರ ಸೇರಿಸಿ.',
        ]
    elif val > 0.55 and sat >= 0.16:
        color_en = 'Light Brown / Sandy-Yellowish appearance'
        color_kn = 'ತಿಳಿ ಕಂದು / ಮರಳು ಮಿಶ್ರಿತ ನೋಟ'
        chars_en = [
            'Light brown tone often corresponds to sandy or alluvial loam.',
            'Usually well-aerated with fast drainage; may need more frequent irrigation.',
        ]
        chars_kn = [
            'ತಿಳಿ ಕಂದು ಬಣ್ಣವು ಸಾಮಾನ್ಯವಾಗಿ ಮರಳು ಮಿಶ್ರಿತ ಅಥವಾ ಮೆಕ್ಕಲು ಮಣ್ಣನ್ನು ಸೂಚಿಸುತ್ತದೆ.',
            'ಗಾಳಿ ಚಲನೆ ಮತ್ತು ನೀರು ಬಸಿದುಹೋಗುವಿಕೆ ವೇಗವಾಗಿರುತ್ತದೆ; ನಿಯಮಿತ ನೀರಾವರಿ ಬೇಕಾಗಬಹುದು.',
        ]
    else:
        color_en = 'Medium Brown (Loamy appearance)'
        color_kn = 'ಮಧ್ಯಮ ಕಂದು (ದೋಮಟ್ ಮಣ್ಣಿನ ನೋಟ)'
        chars_en = [
            'Balanced brown tone is typical of medium-textured loamy soils.',
            'Generally supports good root aeration and moderate moisture retention.',
        ]
        chars_kn = [
            'ಸಮತೋಲಿತ ಕಂದು ಬಣ್ಣವು ಮಧ್ಯಮ ದೋಮಟ್ ಮಣ್ಣಿನ ಲಕ್ಷಣವಾಗಿದೆ.',
            'ಸಾಮಾನ್ಯವಾಗಿ ಬೇರುಗಳಿಗೆ ಉತ್ತಮ ಗಾಳಿ ಮತ್ತು ಮಧ್ಯಮ ತೇವಾಂಶವನ್ನು ಒದಗಿಸುತ್ತದೆ.',
        ]

    # Classify visible surface texture
    if roughness >= 0.065:
        tex_en = 'Coarse / Granular (visible crumbs or sand particles)'
        tex_kn = 'ಒರಟು / ಕಣದ ರಚನೆ (ದೊಡ್ಡ ಕಣಗಳು ಅಥವಾ ಮರಳು ಕಾಣಿಸುತ್ತದೆ)'
    elif roughness >= 0.035:
        tex_en = 'Medium / Loamy surface texture'
        tex_kn = 'ಮಧ್ಯಮ / ದೋಮಟ್ ಮೇಲ್ಮೈ ರಚನೆ'
    else:
        tex_en = 'Fine / Smooth surface (clayey or compacted appearance)'
        tex_kn = 'ನಯವಾದ / ಸೂಕ್ಷ್ಮ ಮೇಲ್ಮೈ (ಜೇಡಿ ಅಥವಾ ಗಟ್ಟಿಯಾದ ನೋಟ)'

    if val < 0.35 and sat > 0.18:
        moist_en = 'Visually darker / appears damp (surface lighting dependent)'
        moist_kn = 'ನೋಟದಲ್ಲಿ ತೇವಾಂಶವಿರುವಂತೆ ಕಾಣುತ್ತದೆ (ಬೆಳಕಿನ ಮೇಲೆ ಅವಲಂಬಿತ)'
    else:
        moist_en = 'Visually dry to moderate surface appearance'
        moist_kn = 'ಮೇಲ್ಮೈ ನೋಟದಲ್ಲಿ ಒಣ ಅಥವಾ ಮಧ್ಯಮ ಸ್ಥಿತಿ'

    limitations_en = (
        'Important limitation: A photograph only shows visible surface colour and texture. '
        'It CANNOT accurately measure Nitrogen (N), Phosphorus (P), Potassium (K), soil pH, or subsurface moisture. '
        'Use a laboratory soil test report for exact NPK and pH values.'
    )
    limitations_kn = (
        'ಪ್ರಮುಖ ಮಿತಿ: ಛಾಯಾಚಿತ್ರವು ಕೇವಲ ಮೇಲ್ಮೈ ಬಣ್ಣ ಮತ್ತು ರಚನೆಯನ್ನು ಮಾತ್ರ ತೋರಿಸುತ್ತದೆ. '
        'ಇದು ಸಾರಜನಕ (N), ರಂಜಕ (P), ಪೊಟ್ಯಾಸಿಯಮ್ (K), ಮಣ್ಣಿನ pH ಅಥವಾ ಆಳದ ತೇವಾಂಶವನ್ನು ನಿಖರವಾಗಿ ಅಳೆಯಲು ಸಾಧ್ಯವಿಲ್ಲ. '
        'ನಿಖರ NPK ಮತ್ತು pH ಮೌಲ್ಯಗಳಿಗೆ ಪ್ರಯೋಗಾಲಯದ ಮಣ್ಣು ಪರೀಕ್ಷಾ ವರದಿ ಬಳಸಿ.'
    )

    return {
        'soil_color': color_kn if lang == 'kn' else color_en,
        'texture_appearance': tex_kn if lang == 'kn' else tex_en,
        'visual_moisture_cue': moist_kn if lang == 'kn' else moist_en,
        'characteristics': chars_kn if lang == 'kn' else chars_en,
        'limitations': limitations_kn if lang == 'kn' else limitations_en,
        'status': 'visual_estimate',
        'metrics': {
            'mean_rgb': [round(r * 255), round(g * 255), round(b * 255)],
            'roughness_index': round(roughness, 4),
        },
    }
