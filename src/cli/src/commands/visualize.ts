import * as fs from 'fs';
import * as path from 'path';
import { runPythonCommand, checkDependencies } from '../python-subprocess';
import { VisualizeOptions } from '../types';

export async function visualizeCommand(options: VisualizeOptions): Promise<void> {
  const rootDir = path.resolve(__dirname, '../../..');

  // Resolve paths relative to current working directory
  const resolvedInput = path.isAbsolute(options.input)
    ? options.input
    : path.resolve(process.cwd(), options.input);

  const resolvedOutput = path.isAbsolute(options.output || '')
    ? options.output!
    : path.resolve(process.cwd(), options.output || '');

  // Validate input file
  if (!fs.existsSync(resolvedInput)) {
    console.error(`Error: Input file not found: ${resolvedInput}`);
    process.exit(1);
  }

  console.log('📊 医嘱级联可视化报告生成器');
  console.log('='.repeat(40));

  // Check Python dependencies
  console.log('\n📦 检查Python依赖...');
  await checkDependencies(rootDir);

  // Determine output path
  let outputPath = resolvedOutput;
  if (!outputPath) {
    const inputBasename = path.basename(resolvedInput, path.extname(resolvedInput));
    outputPath = path.join(path.dirname(resolvedInput), `${inputBasename}.html`);
  }

  console.log('\n🚀 正在生成HTML可视化报告...');
  console.log(`   输入: ${resolvedInput}`);
  console.log(`   输出: ${outputPath}`);

  // Build args for Python CLI: python -m order_cascade visualize --input <input> --output <output>
  const args: string[] = [
    '-m', 'order_cascade', 'visualize',
    '--input', resolvedInput,
    '--output', outputPath
  ];

  const result = await runPythonCommand(args, { timeout: 120000 });

  if (!result.success) {
    console.error('\n❌ HTML生成失败');
    console.error(result.stderr);
    process.exit(1);
  }

  // Verify output file
  if (fs.existsSync(outputPath)) {
    const stats = fs.statSync(outputPath);
    const sizeKB = (stats.size / 1024).toFixed(1);
    console.log(`\n✅ HTML报告已生成: ${outputPath}`);
    console.log(`   文件大小: ${sizeKB} KB`);
    console.log('\n💡 在浏览器中打开HTML文件查看交互式可视化');
  } else {
    console.error('\n⚠️  HTML文件未找到，但Python未报告错误');
    console.log('   请检查Python环境是否正确安装了依赖');
    process.exit(1);
  }
}
