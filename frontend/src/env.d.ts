/// <reference types="astro/client" />
declare namespace App {
  interface Locals {
    me: import('./lib/api').Me;
    /** One id per page request, sent to every backend call and in our error logs, to match them up. */
    requestId: string;
  }
}
