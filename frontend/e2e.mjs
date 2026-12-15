import {chromium} from 'playwright';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
const page=await browser.newPage();
const base='http://127.0.0.1:8080';
async function signIn(user){
  await page.goto(base);
  await page.getByLabel('Kullanıcı adı').fill(user);
  await page.getByLabel('Şifre').fill('ci-only-test-password');
  await page.getByRole('button',{name:'Giriş yap',exact:true}).click();
}
try{
  await signIn('ci-admin');
  await page.getByRole('heading',{name:'Sınav planlama',exact:true}).waitFor();
  await page.getByRole('button',{name:'Sentetik demo oluştur'}).click();
  await page.locator('select').filter({has:page.getByRole('option',{name:/6 sınav · 12 kişi/})}).waitFor();
  await page.getByLabel('Takvim başlangıç tarihi').fill('2027-01-04');
  await page.getByRole('button',{name:'Takvim oluştur'}).click();
  await page.getByRole('button',{name:'Takvimi yayımla'}).waitFor({timeout:90000});
  page.once('dialog',d=>d.accept());
  await page.getByRole('button',{name:'Takvimi yayımla'}).click();
  await page.getByText('Öğrenci ekranına yayımlandı.',{exact:true}).waitFor();
  for(const format of ['PDF','XLSX']){
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:format+' indir'}).click()]);
    assert.ok(download.suggestedFilename().endsWith('.'+format.toLowerCase()));
  }
  await page.getByRole('button',{name:'Kayıtları getir'}).click();
  await page.getByText('run.published',{exact:true}).waitFor();
  await page.getByRole('button',{name:'Çıkış'}).click();
  await page.getByRole('heading',{name:'Oturum aç'}).waitFor();
  await signIn('ci-student');
  await page.getByRole('heading',{name:'Sınavlarım'}).waitFor();
  for(const exam of ['CENG301','CENG315','IE325','IE333'])await page.getByRole('cell',{name:exam,exact:true}).waitFor();
  assert.equal(await page.locator('tbody tr').count(),4);
  await page.screenshot({path:'student-portal.png',fullPage:true});
  console.log('Browser E2E: publication, downloads, audit and double-major portal passed');
}finally{await browser.close();}
