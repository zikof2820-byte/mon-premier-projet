import { Image } from 'react-native';
import type { Item } from '@/data/demo';
import { GarmentPhoto } from './GarmentPhoto';

/** Vignette d'un article : sa vraie photo si elle existe, sinon la photo d'exemple illustrée. */
export function ItemThumb({ item, size, radius }: { item: Item; size: number; radius: number }) {
  if (item.photoUri) {
    return <Image source={{ uri: item.photoUri }} style={{ width: size, height: size, borderRadius: radius }} />;
  }
  return <GarmentPhoto garment={item.garment} hue={item.hue} backdrop={item.backdrop} size={size} radius={radius} />;
}
