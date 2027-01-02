# Versioned configuration and state

* {#m-d8k4vw} USER: "yes, do that, as part of the config migration. I.e. when you see an older version, add this" They approved storing the two launch aliases in the bundled home `.tuicolors` and migrating older home files ahead of custom launch rules.

* {#m-j4t8rw} USER: "When a new app is launched (at least when we launch it from a shell) we should trigger the change to the new app's settings. We might not yet know the state or session_id but we can just set it to the state(launched) settings, and by default map `state(launched): $state(completed)` and `state(launched*): $state(completed*)`" They clarified: "not as a fallback, as a valid configurable state. So one could pick a special color scheme whle somthing is starting up, for example."

* {#m-k7v4cm} USER: "Hmm our .tuicolors state should look like this:" The example used `version: 5.0.0`, with `app(codex)` containing `state(SESSION_ID)` keys above each record's `state`, `pid`, `timestamp`, and `reason` fields. They specified "with state() around the state hash keys".

* {#m-b7v4qc} USER: “shell hooks need some tlc:” An already-open zsh session printed `tuicolors: provide a nonempty reason for the state change` before and after running `echo foo` following the upgrade to version 5.

* {#m-r5j8vk} USER: "1) we need to stop using state and status for the same thing. Use state everywhere.
  2) we need to be able to clean up stale states
  3) we should capture the reason for state changes for debugging purposes
  4) we need to version our .tuicolors and .tuicolors-state files

  Items 1 and 4 requires obvious changes to .tuicolors format and the codebase

  For 2,3,4 change the .tuicolors-state file format. Make it:

  ```
  version: <tuicolors version number when this file was last written>
  states:
    app(<app>):
      <session_id>:
	  state: <state>
        pid: <pid of app>
	  timestamp: <time the state change was made>
	  reason: <message> ;; this will be useful to collect when state is set, especially for blocked and error
  ```

  for 2, when examining the .tuicolors-state file at startup or when the file is changed, check to make sure each PID still exists and is connected to the indicated app (i.e. hasn't been reused). If it is no longer there, remove the session record.

  For 3, add the reason as a required argument when setting state. For working and completed just have it provide the first N characters of the command/prompt that is working/completed

  For 4, when the version no longer matches, we can decide how to migrate files. For this change, just wipe existing .tuicolors-state files, and rewrite .tuicolors files to map "status"->"state" and add version: header. Trigger a migration check every time you read a file, and modularize and stack the migrations. So a migration funtion for an old version just advances the file to the version that was current at the time the migtration was written. Then subsequent migrations can carry it foward, eventually reaching the current version.

  ```
  while (file.versionPrefix != versionCurrentPrefix){
     if (vfMigration[file.versionPrefix]){
       vfMigration[file.version](file);
	 rewrite_file(file)
     }
  }
  ```"
