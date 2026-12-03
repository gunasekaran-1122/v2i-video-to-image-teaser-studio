export const MAX_PHOTO_MB = 5;
const PHOTO_TYPES = new Set(["image/jpeg", "image/jpg", "image/png", "image/webp"]);
const PHOTO_EXTENSIONS = /\.(jpe?g|png|webp)$/i;

export function validatePhotoFile(file) {
  if (!file) return "Choose an image file.";
  if (!PHOTO_TYPES.has(file.type)) return "Choose a JPG, PNG or WebP image.";
  if (!PHOTO_EXTENSIONS.test(file.name)) {
    return "The file extension must be .jpg, .jpeg, .png or .webp.";
  }
  if (file.size > MAX_PHOTO_MB * 1024 * 1024) {
    return `The image must be smaller than ${MAX_PHOTO_MB} MB.`;
  }
  return "";
}
