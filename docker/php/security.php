<?php
// Rejects dangerous constructs in generated PHP (token based, so comments and strings are ignored).
declare(strict_types=1);
$banned = ['eval','exec','shell_exec','system','passthru','proc_open','popen','pcntl_exec','unserialize',
           'assert','create_function','curl_exec','curl_init','fsockopen','md5','sha1','rand','mt_rand','extract'];
$bad = [];
foreach (array_slice($argv, 1) as $file) {
    $tokens = array_values(array_filter(PhpToken::tokenize(file_get_contents($file)),
        fn (PhpToken $t) => !$t->isIgnorable()));
    foreach ($tokens as $i => $t) {
        $name = strtolower(ltrim($t->text, '\\'));
        $previous = $tokens[$i - 1]->text ?? '';
        $called = ($tokens[$i + 1]->text ?? '') === '(' || $t->is(T_EVAL);
        if (($called && in_array($name, $banned, true) && !in_array($previous, ['->', '::', 'function', '?->'], true))
            || $t->text === '`') {
            $bad[] = "$file:{$t->line} banned construct {$t->text}";
        }
    }
}
echo implode("\n", $bad);
exit($bad ? 1 : 0);
