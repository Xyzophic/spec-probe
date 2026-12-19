CREATE TABLE `first_checks` (
	`id` integer PRIMARY KEY NOT NULL,
	`total` integer NOT NULL
);
--> statement-breakpoint
CREATE TABLE `pending_checks` (
	`ticket` text PRIMARY KEY NOT NULL,
	`expires` integer NOT NULL
);
