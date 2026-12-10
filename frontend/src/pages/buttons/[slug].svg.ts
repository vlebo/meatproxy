import type { APIRoute, GetStaticPaths } from 'astro';
import { BUTTONS, buttonSvg } from '../../data/buttons';

export const prerender = true;
export const getStaticPaths: GetStaticPaths = () => BUTTONS.map((b) => ({ params: { slug: b.slug }, props: { b } }));
export const GET: APIRoute = ({ props }) =>
  new Response(buttonSvg(props.b), { headers: { 'Content-Type': 'image/svg+xml; charset=utf-8' } });
